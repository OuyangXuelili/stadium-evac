"""Nhận vé, quét cổng, camera và sự kiện ở ghế qua API trong lúc trận đấu diễn ra.

Mỗi dòng nhận được nằm trong bảng feed_row. Lúc cần chốt số người thì đưa các dòng đó qua đúng phần kiểm tra và
đối chiếu trong headcount.py, nên gửi qua API hay nộp file CSV đều ra cùng một kết quả.

Nhận: vé, lượt quét, số camera, sự kiện gửi bằng khóa. Trả: các dòng đã lưu, số người hiện tại, dòng sai kèm lý do."""
import hashlib
import hmac
import re
import secrets
from time import time
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.dialects import postgresql, sqlite

from db import Feed, FeedRow, Headcount, StandVersion

from . import dataset, headcount as counting
from accounts.auth import audit, digest, require
from stands.spec import stand_of

KINDS = ("tickets", "gate", "camera", "events")
BATCH = 2000  # số dòng tối đa mỗi lượt gửi

Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
Clock = Annotated[str, Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]
Small = Annotated[int, Field(ge=0, lt=1_000_000)]


class Row(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TicketRow(Row):
    """Một vé đã bán. Hai người đi cùng phải nằm trong cùng một lượt gửi."""
    ticket_id: Code
    block: Small
    row: Small
    seat_number: Small
    age_group: Literal["adult", "young", "older", "child"]
    support: Literal["", "assisted", "wheelchair"] = ""
    companion_ticket_id: Annotated[str, StringConstraints(strip_whitespace=True, max_length=64)] = ""
    seat_class: Literal["", "vip", "standard", "wheelchair"] = ""


class GateRow(Row):
    """Một lượt quét vé ở cổng."""
    ticket_id: Code
    gate: Annotated[str, StringConstraints(strip_whitespace=True, max_length=20)] = ""
    time: Clock


class CameraRow(Row):
    """Số người vào và ra ở một lối trong khoảng giờ bắt đầu từ time."""
    time: Clock
    exit_id: Annotated[str, StringConstraints(max_length=8)]
    count_in: Small
    count_out: Small


class EventRow(Row):
    """Một sự kiện của vé: qua máy quét mặt, ngồi vào ghế, rời ghế. Không gửi ảnh hay dữ liệu khuôn mặt."""
    ticket_id: Code
    event_type: Literal["ticket_scan", "face_scan", "seat_enter", "seat_leave"]
    time: Clock


# Các cột làm nên một dòng. Gửi lại dòng đã có thì không tính thêm, nên thiết bị mất mạng cứ gửi lại.
SAME = {"tickets": ("ticket_id",), "gate": ("ticket_id", "gate", "time"), "camera": ("time", "exit_id"), "events": ("ticket_id", "event_type", "time")}


def view(feed: Feed) -> dict:
    return {"id": feed.id, "name": feed.name, "version_id": feed.version_id, "opened": feed.opened, "closed": feed.closed}


def new_key(feed: Feed, kind: str) -> str:
    """Khóa chỉ hiện một lần lúc tạo, database chỉ giữ mã băm."""
    key = secrets.token_urlsafe(32)
    feed.keys = {**(feed.keys or {}), kind: digest(key)}
    return key


def open_feed(w, name: str) -> dict:
    require(w.actor, "engineer")
    _, version = w.product_stand()
    feed = Feed(organization_id=w.org, version_id=version.id, author_id=w.actor.user_id, name=name, opened=time(),
                salt=secrets.token_hex(32), keys={})
    keys = {kind: new_key(feed, kind) for kind in KINDS}
    w.s.add(feed)
    w.s.flush()
    audit(w.s, w.actor, "feed_open", feed.id)
    return view(feed) | {"keys": keys}


def replace_key(w, key: str, kind: str) -> dict:
    """Cấp khóa mới cho một nguồn. Khóa cũ hết dùng được ngay."""
    feed = w.find(Feed, key)
    require(w.actor, "engineer")
    fresh = new_key(feed, kind)
    audit(w.s, w.actor, "feed_key", feed.id)
    return {"kind": kind, "key": fresh}


def close(w, key: str) -> dict:
    feed = w.find(Feed, key)
    require(w.actor, "engineer")
    if feed.closed is None:
        feed.closed = time()
        audit(w.s, w.actor, "feed_close", feed.id)
    return view(feed)


def feeds(w) -> list[dict]:
    return [view(f) for f in w.s.scalars(w.query(Feed).order_by(Feed.opened.desc()))]


def device(s, key: str, kind: str, submitted: str) -> Feed:
    """Khóa của nguồn nào chỉ gửi được dữ liệu của nguồn đó, vào đúng đợt đó."""
    feed = s.get(Feed, key)
    known = feed.keys.get(kind, "") if feed else ""
    if not hmac.compare_digest(known.encode(), digest(submitted).encode()):
        raise HTTPException(401, "Khóa thiết bị không đúng")
    if feed.closed is not None:
        raise HTTPException(409, "Đợt nhận dữ liệu này đã đóng")
    return feed


def stored(s, feed: Feed, kind: str) -> list[FeedRow]:
    return list(s.scalars(select(FeedRow).where(FeedRow.feed_id == feed.id, FeedRow.kind == kind)
                          .order_by(FeedRow.received, FeedRow.position)))


def receive(s, feed: Feed, kind: str, rows: list[Row]) -> dict:
    """Ghi các dòng mới. duplicate: đã có y hệt; conflict: đã có nhưng khác nội dung, giữ bản đến trước."""
    hide = lambda code: hmac.new(feed.salt.encode(), code.encode(), hashlib.sha256).hexdigest()[:32] if code else ""  # noqa: E731
    bodies = [{k: hide(str(v)) if k.endswith("ticket_id") else str(v) for k, v in r.model_dump().items()} for r in rows]
    keys = ["|".join(b[c] for c in SAME[kind]) for b in bodies]
    version = s.get(StandVersion, feed.version_id)
    if kind == "camera":
        doors = stand_of(version.spec).exits
        if wrong := sorted({b["exit_id"] for b in bodies} - set(doors)):
            raise HTTPException(422, f"Không có lối ra {', '.join(wrong)}")
    if kind == "tickets":
        check_tickets(s, feed, version, keys, bodies)
    first, now = {}, time()
    for i, k in enumerate(keys):
        first.setdefault(k, {"feed_id": feed.id, "kind": kind, "key": k, "ref": uuid4().hex, "body": bodies[i],
                             "received": now, "position": i})
    # Hai thiết bị gửi cùng một dòng cùng lúc: database chỉ nhận một, dòng kia bị bỏ qua thay vì báo lỗi
    insert = (sqlite if s.bind.dialect.name == "sqlite" else postgresql).insert(FeedRow)
    s.execute(insert.on_conflict_do_nothing(index_elements=["feed_id", "kind", "key"]), list(first.values()))
    kept, names = {}, list(first)
    for i in range(0, len(names), 500):
        kept |= {r.key: r for r in s.execute(select(FeedRow.key, FeedRow.ref, FeedRow.body).where(
            FeedRow.feed_id == feed.id, FeedRow.kind == kind, FeedRow.key.in_(names[i:i + 500])))}
    new = {k for k in names if kept[k].ref == first[k]["ref"]}
    conflict = [i for i, k in enumerate(keys) if kept[k].body != bodies[i]]
    return {"received": len(rows), "new": len(new), "duplicate": len(rows) - len(new) - len(conflict), "conflict": conflict}


def check_tickets(s, feed, version, keys, bodies) -> None:
    """Kiểm vé ngay lúc nhận: ghế có thật, chưa bán, đúng khu, đủ người đi cùng. Một vé sai thì không nhận cả lượt gửi."""
    old = stored(s, feed, "tickets")
    known = {r.key for r in old}
    fresh = {}
    for i, k in enumerate(keys):
        if k not in known:
            fresh.setdefault(k, i)
    if not fresh:
        return
    issues, places = [], list(fresh.values())
    counting.read_tickets(stand_of(version.spec), [r.body for r in old] + [bodies[i] for i in places], issues,
                          dataset.classes(s, version.id))
    if issues:
        text = []
        for issue in issues[:counting.SHOWN]:
            n = issue["line"] - 2 - len(old)
            where = f"Vé thứ {places[n] + 1} trong lượt gửi" if n >= 0 else "Một vé đã nhận trước đó"
            text.append(f"{where}: {re.sub(r' ở dòng [0-9]+', '', issue['message'])}")
        more = len(issues) - counting.SHOWN
        raise HTTPException(422, "; ".join(text) + (f"; và {more} lỗi khác" if more > 0 else ""))


def status(w, key: str) -> dict:
    """Số người tính tới lúc này, từ những dòng đã nhận."""
    feed = w.find(Feed, key)
    got = {k: [r.body for r in stored(w.s, feed, k)] for k in KINDS}
    sold = {t["ticket_id"] for t in got["tickets"]}
    scans = {g["ticket_id"] for g in got["gate"]} | {e["ticket_id"] for e in got["events"]}
    last = {}
    for e in sorted((e for e in got["events"] if e["event_type"] in ("seat_enter", "seat_leave")), key=lambda e: e["time"]):
        last[e["ticket_id"]] = e["event_type"]
    places = [v for c, v in last.items() if c in sold]
    times = [r["time"] for k in ("gate", "camera", "events") for r in got[k]]
    return view(feed) | {
        "rows": {k: len(v) for k, v in got.items()}, "latest": max(times, default=None),
        "sold": len(sold), "inside": len(scans & sold), "unknown": len(scans - sold),
        "seated": places.count("seat_enter"), "left": places.count("seat_leave"),
        "camera": sum(int(r["count_in"]) - int(r["count_out"]) for r in got["camera"]) if got["camera"] else None}


def settle(w, key: str, name: str) -> dict:
    """Chốt số người từ những dòng đã nhận tới lúc này. Đợt nhận vẫn mở, chốt được nhiều lần."""
    feed = w.find(Feed, key)
    require(w.actor, "engineer")
    got = {k: [r.body for r in stored(w.s, feed, k)] for k in KINDS}
    if not got["tickets"]:
        raise HTTPException(422, "Chưa nhận được vé nào")
    if not got["gate"] and not got["events"]:
        raise HTTPException(422, "Chưa nhận được lượt quét nào")
    got["gate"].sort(key=lambda r: r["time"])  # mạng chậm có thể làm lượt quét sau tới trước
    version = w.s.get(StandVersion, feed.version_id)
    built, dropped = stand_of(version.spec), 0
    dataset.fill_seats(w.s, version)
    classes = dataset.classes(w.s, version.id)
    while True:
        try:
            found = counting.count(built, got["tickets"], got["gate"] or None, got["camera"] or None, classes, got["events"] or None)
            break
        except counting.Rejected as e:
            # Vé đã kiểm lúc nhận. Còn lại là sự kiện trái thứ tự, ví dụ rời ghế khi chưa ngồi: bỏ dòng đó, không chặn cả đợt
            wrong = {i["line"] - 2 for i in e.issues if i["file"] == "events"}
            if not wrong:
                raise
            got["events"] = [r for n, r in enumerate(got["events"]) if n not in wrong]
            dropped += len(wrong)
    if dropped:
        found["notes"].append(f"{dropped} sự kiện trái thứ tự, đã bỏ qua")
    item = Headcount(organization_id=w.org, version_id=version.id, author_id=w.actor.user_id, name=name, source="api",
                     created=time(), notes=[], chosen=None)
    w.save_count(item, found, built)
    w.s.flush()
    audit(w.s, w.actor, "headcount", item.id)
    return w.headcount(item)

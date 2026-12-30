"""Đợt nhận dữ liệu của một trận: mở đợt, cấp khóa, nhận vé, sự kiện, camera của mọi khu bằng một khóa, xem tình trạng.

Tên cột theo bảng dữ liệu khách (areas, seats, customers, tickets, events). Dòng gửi sau thay dòng gửi trước nên đổi ghế, hủy vé, sửa số
camera chỉ cần gửi lại. Kiểm từng dòng ở intake_rows.py, kiểm giữa các dòng ở intake_checks.py, chốt số người ở intake_results.py.

Nhận: các dòng gửi kèm khóa. Trả: số dòng đã ghi, dòng sai kèm lý do, số người từng khu tới lúc này."""
import hmac
import secrets
from collections import Counter
from datetime import date
from time import time

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.dialects import postgresql, sqlite

from db import Intake, IntakeRow, Seat, StandVersion

from . import dataset
from accounts.access import check
from accounts.auth import audit, digest, require
from .intake_checks import hour, live, problems, timeline, trouble
from .intake_rows import COLUMNS, Plan, Wrong, clean

BATCH = 10_000  # số dòng tối đa mỗi lượt gửi, đủ cho cả danh sách vé


# Mở đợt, khóa

def view(item: Intake) -> dict:
    return {"id": item.id, "name": item.name, "match_date": item.day, "areas": [a["code"] for a in item.areas], "opened_at": item.opened,
            "closed_at": item.closed, "last_received_at": item.touched}


def product_areas(w) -> list[dict]:
    """Các khu đã đặt chung một hệ tọa độ, xếp dọc khán đài. Chưa đặt chung thì chỉ có khu đang dùng."""
    home, version = w.product_stand()
    stands = [r for r in w.product_stands() if r.venue_id == home.venue_id and r.facts.get("place")]
    areas, shift = [], 0
    for stand in stands or [home]:
        version = w.find(StandVersion, stand.current_id)
        dataset.fill_seats(w.s, version)
        areas.append({"code": stand.facts["place"]["code"] if stands else stand.name, "version_id": version.id, "shift": shift})
        shift += max(w.s.scalars(select(Seat.block).where(Seat.version_id == version.id)))
    check(len({a["code"] for a in areas}) == len(areas), "Hai khu đang trùng mã, sửa mã khu trong cấu hình rồi nạp lại")
    return areas


def open_intake(w, name: str, day: date) -> dict:
    require(w.actor, "engineer")
    keys = {"write_key": secrets.token_urlsafe(32), "read_key": secrets.token_urlsafe(32)}
    item = Intake(organization_id=w.org, author_id=w.actor.user_id, name=name, day=day.isoformat(), areas=product_areas(w),
                  opened=time(), salt=secrets.token_hex(32), write_key=digest(keys["write_key"]), read_key=digest(keys["read_key"]))
    w.s.add(item)
    w.s.flush()
    audit(w.s, w.actor, "intake_open", item.id)
    return view(item) | keys


def replace_key(w, key: str, kind: str) -> dict:
    """Cấp khóa mới. Khóa cũ hết dùng được ngay."""
    item, fresh = w.find(Intake, key), secrets.token_urlsafe(32)
    require(w.actor, "engineer")
    setattr(item, f"{kind}_key", digest(fresh))
    audit(w.s, w.actor, "intake_key", item.id)
    return {f"{kind}_key": fresh}


def close(w, key: str) -> dict:
    item = w.find(Intake, key)
    require(w.actor, "engineer")
    if item.closed is None:
        item.closed = time()
        audit(w.s, w.actor, "intake_close", item.id)
    return view(item)


def intakes(w) -> list[dict]:
    return [view(i) for i in w.s.scalars(w.query(Intake).order_by(Intake.opened.desc()))]


def arrived(w, key: str) -> dict:
    """Như status, nhưng xem bằng tài khoản kỹ sư thay cho khóa của đợt."""
    item = w.find(Intake, key)
    require(w.actor, "engineer")
    return status(w.s, item, Plan(w.s, item.areas))


def enter(s, key: str, submitted: str, write: bool) -> Intake:
    """Khóa đọc chỉ xem được, khóa ghi vừa gửi vừa xem được. Khóa chỉ dùng cho đúng đợt của nó."""
    item, given = s.get(Intake, key), digest(submitted).encode()
    writer = hmac.compare_digest((item.write_key if item else "").encode(), given)
    reader = hmac.compare_digest((item.read_key if item else "").encode(), given)
    if not writer and not reader:
        raise HTTPException(401, "Khóa không đúng, hoặc không có đợt nhận này")
    if write and not writer:
        raise HTTPException(403, "Khóa này chỉ để đọc")
    if write:
        # ghi một ô trước để giữ chỗ: hai lượt gửi cùng lúc phải xếp hàng, không đè lên nhau
        s.execute(update(Intake).where(Intake.id == key).values(touched=time()))
        s.refresh(item)
        if item.closed is not None:
            raise HTTPException(409, "Đợt nhận này đã đóng")
    return item


# Nhận dữ liệu

def stored(s, item: Intake, kind: str, keys: list[str] | None = None) -> dict[str, tuple[dict, float]]:
    query = select(IntakeRow.key, IntakeRow.body, IntakeRow.updated).where(IntakeRow.intake_id == item.id, IntakeRow.kind == kind)
    parts = [query] if keys is None else [query.where(IntakeRow.key.in_(keys[i:i + 500])) for i in range(0, len(keys), 500)]
    return {r.key: (r.body, r.updated) for q in parts for r in s.execute(q)}


def receive(s, item: Intake, plan: Plan, kind: str, rows: list[dict], whole_list: bool = False, trial: bool = False) -> dict:
    """Dòng đúng thì ghi, dòng sai thì trả lại kèm lý do.
    whole_list: rows là toàn bộ vé hiện có, vé không còn trong danh sách coi như đã hủy. Khi đó có một dòng sai là không ghi gì."""
    good, issues, lines = [], [], {}
    for n, raw in enumerate(rows, 1):
        try:
            key, body, at = clean(item, plan, kind, raw)
        except Wrong as e:
            issues += [{"line": n, "column": c, "reason": m} for c, m in e.args[0]]
            continue
        if whole_list and key in lines:
            issues.append({"line": n, "column": "ticket_id", "reason": f"mã vé đã có ở dòng {lines[key]}"})
            continue
        lines[key] = n
        good.append((key, body, at))
    if whole_list:
        # còn dòng sai thì chưa xét người đi kèm, vì vé kia có thể nằm ở chính dòng sai
        issues += [{"line": lines[k], "column": c, "reason": m} for k, c, m in trouble({k: b for k, b, _ in good}) if c == "seat_number" or not issues]
    done = {"received": len(rows), "errors": issues, "ignored_columns": sorted({c for r in rows for c in r} - set(COLUMNS[kind])), "saved": False}
    if whole_list and issues and not trial:
        return done

    now, count, fresh = time(), Counter(new=0, updated=0, duplicate=0, outdated=0), {}
    before = stored(s, item, kind, None if whole_list else [k for k, _, _ in good])
    for key, body, at in good:
        old, stamp = fresh.get(key) or before.get(key), at or now
        if old and not whole_list and stamp < old[1]:
            count["outdated"] += 1  # bản đang giữ mới hơn
            continue
        count["new" if old is None else "duplicate" if old[0] == body else "updated"] += 1
        if old is None or old[0] != body or at and at != old[1]:
            fresh[key] = (body, stamp)
    if whole_list:
        # giữ giờ cập nhật cũ, để vé xuất hiện lại trong lần gửi sau vẫn được nhận
        gone = {k: ({"cancelled": True}, at) for k, (body, at) in before.items() if k not in lines and not body.get("cancelled")}
        fresh, count["cancelled"] = fresh | gone, len(gone)
    if fresh:
        insert = (sqlite if s.bind.dialect.name == "sqlite" else postgresql).insert(IntakeRow)
        s.execute(insert.on_conflict_do_update(index_elements=["intake_id", "kind", "key"], set_={
            "body": insert.excluded.body, "updated": insert.excluded.updated}),
            [{"intake_id": item.id, "kind": kind, "key": k, "body": b, "updated": at} for k, (b, at) in fresh.items()])
    return done | count | {"saved": bool(good)}


def everything(s, item: Intake) -> tuple[dict[str, dict], list[dict], list[dict]]:
    tickets, events, counts = ({k: b for k, (b, _) in stored(s, item, kind).items()} for kind in COLUMNS)
    return tickets, list(events.values()), list(counts.values())


def status(s, item: Intake, plan: Plan) -> dict:
    """Đang có gì, tính tới lúc này. must_fix khác rỗng thì chưa chốt được."""
    tickets, events, counts = everything(s, item)
    here, seen = live(tickets), timeline(item, events)
    areas = {code: {"area": code, "tickets": 0, "entered": 0, "in_seat": 0, "left_seat": 0, "camera": None} for code in plan.areas}
    for k, t in here.items():
        one, been = areas[plan.seats[t["block"], t["row"], t["seat_number"]].area], seen.get(k)
        one["tickets"] += 1
        one["entered"] += been is not None
        one["in_seat"] += been is not None and been["last"] == "seat_enter"
        one["left_seat"] += been is not None and been["last"] == "seat_leave"
    for c in counts:
        one = areas[plan.doors[c["exit_id"]][0]]
        one["camera"] = (one["camera"] or 0) + c["count_in"] - c["count_out"]
    return view(item) | {
        "tickets": len(here), "cancelled_tickets": len(tickets) - len(here), "events": len(events), "camera": len(counts),
        "latest_event": hour(max(e["occurred_at"] for e in events)) if events else None,
        "entered_without_ticket": len(seen.keys() - here.keys()), "by_area": list(areas.values()), "must_fix": problems(tickets, counts)}


def trial(s, item: Intake, plan: Plan, parts: dict[str, list[dict] | None]) -> dict:
    """Chạy đúng phần nhận thật rồi bỏ hết, để biết trước dòng nào sai và số người ra bao nhiêu."""
    got = {kind: receive(s, item, plan, kind, rows, kind == "tickets", True) for kind, rows in parts.items() if rows}
    after = status(s, item, plan)
    s.rollback()
    for one in got.values():
        one["saved"] = False
    return {"valid": not after["must_fix"] and not any(one["errors"] for one in got.values()), **{k: got.get(k) for k in COLUMNS}, "status_after": after}

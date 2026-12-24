"""Kho dữ liệu đầu vào: ghế của từng mặt bằng, vé, số camera và khán giả đã chốt.

Chiều đi một hướng: file CSV -> headcount.py kiểm và đối chiếu -> bảng ở đây -> engine_input.py -> engine.
Không chỗ nào khác được ghi vào các bảng này."""
from collections import Counter
from types import SimpleNamespace

from sqlalchemy import insert, select

from db import Area, Audience, CameraCount, Headcount, Seat, SourceFile, StandVersion, Ticket
from evac.audience import seat_labels

from .headcount import CLASSES
from .simulation import stand_of

COMMON = {"name": "chung", "class": "thuong"}  # mặt bằng chưa chia khu


def area_of(areas: list[dict], block: int, row: int) -> str:
    """areas: [{"name", "class", "blocks": [1, 2], "rows": [1, 3], "doors": ["1"], "step_free": false, "time_limit": 360}]
    rows bỏ trống = mọi hàng, doors bỏ trống = cửa nào cũng được. Khu ghi trước được xét trước."""
    for a in areas:
        low, high = a.get("rows") or (1, 10_000)
        if block in a["blocks"] and low <= row <= high:
            return a["name"]
    raise ValueError(f"Khối {block}, hàng {row} chưa thuộc khu nào")


def seat_rows(version: StandVersion, areas: list[dict] | None = None) -> list[dict]:
    stand = stand_of(version.spec)
    return [{"version_id": version.id, "idx": i, "block": b, "row": r, "number": n, "x": x, "y": y,
             "area": area_of(areas, b, r) if areas else COMMON["name"]}
            for i, ((b, r, n), (x, y)) in enumerate(zip(seat_labels(stand), stand.seats))]


def area_rows(version: StandVersion, areas: list[dict] | None = None) -> list[dict]:
    exits = set(stand_of(version.spec).exits)
    for a in areas or []:
        if a["class"] not in CLASSES:
            raise ValueError(f"Khu {a['name']}: hạng ghế “{a['class']}” không đúng")
        if wrong := set(a.get("doors", [])) - exits:
            raise ValueError(f"Khu {a['name']}: không có cửa {', '.join(sorted(wrong))}")
    return [{"version_id": version.id, "name": a["name"], "seat_class": a["class"], "doors": a.get("doors", []),
             "step_free": a.get("step_free", False), "time_limit": a.get("time_limit")} for a in areas or [COMMON]]


def layout_of(version: StandVersion, areas: list[dict] | None = None) -> list:
    """Khu của từng ghế khi chưa lưu, để so với bản đang dùng."""
    known = {a["name"]: a for a in area_rows(version, areas)}
    return [(r["area"], known[r["area"]]["seat_class"], known[r["area"]]["doors"], known[r["area"]]["step_free"], known[r["area"]]["time_limit"])
            for r in seat_rows(version, areas)]


def fill_seats(s, version: StandVersion, areas: list[dict] | None = None) -> None:
    """Ghi ghế một lần khi mặt bằng được xác nhận. Đã có thì thôi, vì bản đã xác nhận không đổi."""
    if s.scalar(select(Seat.idx).where(Seat.version_id == version.id).limit(1)) is None:
        s.flush()
        s.execute(insert(Area), area_rows(version, areas))
        s.execute(insert(Seat), seat_rows(version, areas))


def seats(s, version_id: str) -> list:
    """Các dòng (idx, area, seat_class, doors, step_free, time_limit) theo thứ tự ghế."""
    areas = {a.name: a for a in s.scalars(select(Area).where(Area.version_id == version_id))}
    found = s.execute(select(Seat.idx, Seat.area).where(Seat.version_id == version_id).order_by(Seat.idx))
    return [SimpleNamespace(idx=i, area=n, seat_class=areas[n].seat_class, doors=areas[n].doors, step_free=areas[n].step_free,
                            time_limit=areas[n].time_limit)
            for i, n in found]


def areas(s, version_id: str) -> list[dict]:
    return [{"name": a.name, "seat_class": a.seat_class, "doors": a.doors, "step_free": a.step_free, "time_limit": a.time_limit}
            for a in s.scalars(select(Area).where(Area.version_id == version_id).order_by(Area.name))]


def classes(s, version_id: str) -> list[str] | None:
    """Hạng của từng ghế; None khi mặt bằng chưa chia khu, để không bắt lỗi oan."""
    found = seats(s, version_id)
    return None if all(r.area == COMMON["name"] for r in found) else [r.seat_class for r in found]


def save_import(s, item: Headcount, found: dict) -> None:
    key = {"headcount_id": item.id}
    if found["files"]:
        s.execute(insert(SourceFile), [key | f for f in found["files"]])
    s.execute(insert(Ticket), [key | {"version_id": item.version_id, "person_group": t["group"]}
                               | {k: t[k] for k in ("number", "seat", "mate", "scanned", "gate")} for t in found["tickets"]])
    if found["counts"]:
        s.execute(insert(CameraCount), [key | c for c in found["counts"]])


def tickets(s, headcount_id: str) -> list[dict]:
    return [{"number": t.number, "seat": t.seat, "group": t.person_group, "mate": t.mate, "scanned": t.scanned}
            for t in s.scalars(select(Ticket).where(Ticket.headcount_id == headcount_id).order_by(Ticket.number))]


def save_audience(s, item: Headcount, people: list[dict], origin: str, known: set[int] | None = None) -> None:
    """known: ghế có vé. Người ngồi ghế không có vé là người thêm vào cho khớp số camera."""
    s.execute(insert(Audience), [{
        "headcount_id": item.id, "version_id": item.version_id, "seat": p["seat"], "person_group": p["group"],
        "mate": p["mate"], "origin": origin if known is None or p["seat"] in known else "camera"} for p in people])


def people(s, headcount_id: str) -> list[dict]:
    return [{"seat": a.seat, "group": a.person_group, "mate": a.mate}
            for a in s.scalars(select(Audience).where(Audience.headcount_id == headcount_id).order_by(Audience.seat))]


def prepare(s) -> Counter:
    """Đưa dữ liệu của bản trước sang bảng mới. Chạy lại bao nhiêu lần cũng được, cột cũ không bị đụng tới."""
    done = Counter()
    ready = select(Seat.version_id).distinct()
    for version in s.scalars(select(StandVersion).where(StandVersion.confirmed_at.is_not(None), StandVersion.id.not_in(ready))):
        fill_seats(s, version)
        done["versions"] += 1
    moved = select(Audience.headcount_id).union(select(Ticket.headcount_id))
    for item in s.scalars(select(Headcount).where(Headcount.people.is_not(None), Headcount.id.not_in(moved))):
        old = item.people
        if item.chosen:
            save_audience(s, item, old, "old")
            if people(s, item.id) != sorted(old, key=lambda p: p["seat"]):
                raise RuntimeError(f"Chép khán giả của lần chốt {item.id} không khớp bản cũ")
        elif old:
            save_import(s, item, {"files": [], "counts": [], "tickets": [
                {"number": int(n), "seat": t["seat"], "group": t["group"], "scanned": True, "gate": None,
                 "mate": None if t["mate"] is None else int(t["mate"])} for n, t in old]})
        done["headcounts"] += 1
    return done

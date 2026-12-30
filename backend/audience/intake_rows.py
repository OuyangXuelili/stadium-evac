"""Kiểm từng dòng vé, sự kiện, camera gửi tới một đợt nhận. Mỗi dòng xét riêng; lỗi giữa nhiều dòng ở intake_checks.py.

Nhận: một dòng thô và danh sách ghế, lối ra của khán đài. Trả: dòng sạch đã băm mã vé, hoặc mọi ô sai kèm lý do."""
import hashlib
import hmac
from collections import Counter
from datetime import UTC, date, datetime, timedelta, timezone
from time import time
from types import SimpleNamespace

from sqlalchemy import select

from db import Area, Intake, Seat, StandVersion

from . import headcount as counting
from stands.spec import stand_of

LOCAL = timezone(timedelta(hours=7))  # giờ Việt Nam, dùng để in giờ và tính ngày diễn ra trận
DAYS = 2  # nhận sự kiện từ 0 giờ ngày diễn ra trận tới hết ngày hôm sau
AHEAD = 600  # đồng hồ nơi gửi được nhanh hơn máy này bao nhiêu giây


# Từng ô dữ liệu: nhận giá trị thô, trả giá trị sạch, sai thì báo bằng câu người gửi hiểu được

def text(limit: int, need: bool = True):
    def read(value):
        if value is None or value == "":
            if need:
                raise ValueError("thiếu cột này hoặc để trống")
            return ""
        if not isinstance(value, (str, int)) or isinstance(value, bool):
            raise ValueError("phải là chữ hoặc số")
        value = str(value).strip()
        if len(value) > limit or not value and need:
            raise ValueError(f"phải có từ 1 đến {limit} ký tự")
        return value
    return read


def whole(value) -> int:
    if isinstance(value, float) and value.is_integer():  # công cụ bảng hay ghi số 5 thành 5.0
        value = int(value)
    found = counting.number(text(20)(value))
    if found is None:
        raise ValueError(f"“{value}” không phải số nguyên từ 0 đến 999999")
    return found


def one_of(*names, default=None):
    def read(value):
        value = text(40, default is None)(value) or default
        if value not in names:
            raise ValueError(f"“{value}” không đúng, chỉ nhận: {', '.join(n or 'để trống' for n in names)}")
        return value
    return read


def moment(value) -> datetime:
    try:
        found = datetime.fromisoformat(text(40)(value))
        if found.tzinfo:
            return found.astimezone(UTC)
    except (ValueError, OverflowError):
        raise ValueError(f"“{value}” không phải ngày giờ, cần dạng 2026-12-24T19:05:30+07:00") from None
    raise ValueError(f"“{value}” thiếu múi giờ, cần dạng 2026-12-24T19:05:30+07:00")


def edited(value) -> float | None:
    if value is None or value == "":
        return None
    at = moment(value).timestamp()
    if at > time() + AHEAD:
        raise ValueError(f"“{value}” ở tương lai")
    return at


COLUMNS = {
    "tickets": {"ticket_id": text(64), "area": text(130, False), "block": whole, "row": whole, "seat_number": whole,
                "age_group": one_of(*counting.KINDS), "seat_class": one_of("", *counting.CLASSES, default=""),
                "support": one_of(*counting.NEEDS, default=""), "companion_ticket_id": text(64, False),
                "status": one_of("sold", "cancelled", default="sold"), "updated_at": edited},
    "events": {"ticket_id": text(64), "event_type": one_of(*counting.EVENTS), "occurred_at": moment, "location": text(20, False)},
    "camera": {"exit_id": text(130), "start_time": moment, "end_time": moment, "count_in": whole, "count_out": whole, "updated_at": edited},
}


class Plan:
    """Ghế và lối ra của cả khán đài, số khối chạy liền từ khu này sang khu kia nên không khối nào trùng số."""

    def __init__(self, s, areas: list[dict]):
        self.areas, self.seats, self.doors = {a["code"]: a for a in areas}, {}, {}
        for a in areas:
            version = s.get(StandVersion, a["version_id"])
            zones = {z.name: z.seat_class for z in s.scalars(select(Area).where(Area.version_id == version.id))}
            for i, block, row, number, zone in s.execute(select(Seat.idx, Seat.block, Seat.row, Seat.number, Seat.area).where(
                    Seat.version_id == version.id).order_by(Seat.block, Seat.row, Seat.number)):
                self.seats[block + a["shift"], row, number] = SimpleNamespace(
                    area=a["code"], idx=i, zone=a["code"] if len(zones) == 1 else f"{a['code']} {zone}", seat_class=zones[zone])
            for door in stand_of(version.spec).exits:
                self.doors[f"{a['code']}-{door}"] = (a["code"], door)

    def report(self) -> dict:
        """Danh sách ghế và lối ra chuẩn, để nơi gửi nạp vào bảng areas và seats."""
        sizes = Counter((s.zone, s.seat_class) for s in self.seats.values())
        return {"areas": [{"name": k, "seat_class": h, "seat_count": n} for (k, h), n in sizes.items()],
                "seats": [{"area": s.zone, "seat_class": s.seat_class, "block": b, "row": r, "seat_number": n} for (b, r, n), s in self.seats.items()],
                "exits": [{"exit_id": d, "area": a} for d, (a, _) in self.doors.items()]}


def day_start(item: Intake) -> datetime:
    return datetime.combine(date.fromisoformat(item.day), datetime.min.time(), LOCAL)


def minute(item: Intake, at: str) -> int:
    return int((datetime.fromisoformat(at) - day_start(item)).total_seconds() // 60)


def clean(item: Intake, plan: Plan, kind: str, raw: dict) -> tuple[str, dict, float | None]:
    """Một dòng thô thành (khóa, nội dung lưu, giờ cập nhật). Sai thì báo mọi ô sai của dòng đó."""
    row, wrong = {}, []
    columns = COLUMNS[kind]
    if kind == "tickets" and raw.get("status") == "cancelled":  # hủy vé chỉ cần mã vé
        columns = {c: columns[c] for c in ("ticket_id", "status", "updated_at")}
    for name, read in columns.items():
        try:
            row[name] = read(raw.get(name))
        except ValueError as e:
            wrong.append((name, str(e)))
    first, last = day_start(item), day_start(item) + timedelta(days=DAYS)
    for name in ("occurred_at", "start_time", "end_time"):
        if name in row and not first <= row[name] < last:
            wrong.append((name, f"“{raw[name]}” ngoài thời gian của trận, đợt này nhận từ {first:%d/%m/%Y} tới hết ngày hôm sau, giờ Việt Nam"))
    if wrong:
        raise Wrong(wrong)

    def hide(code):
        return hmac.new(item.salt.encode(), code.encode(), hashlib.sha256).hexdigest()[:32] if code else ""
    if kind == "tickets":
        if row["status"] == "cancelled":
            return hide(row["ticket_id"]), {"cancelled": True}, row["updated_at"]
        seat = plan.seats.get((row["block"], row["row"], row["seat_number"]))
        if seat is None:
            raise Wrong([("seat_number", f"không có ghế khối {row['block']}, hàng {row['row']}, ghế {row['seat_number']}")])
        if row["area"] not in ("", seat.zone):
            raise Wrong([("area", f"ghế này thuộc khu {seat.zone}, không phải {row['area']}")])
        if row["seat_class"] not in ("", seat.seat_class):
            raise Wrong([("seat_class", f"vé hạng {row['seat_class']} nhưng ghế thuộc hạng {seat.seat_class}")])
        return hide(row["ticket_id"]), {k: row[k] for k in ("block", "row", "seat_number", "age_group", "support")} | {
            "companion_ticket_id": hide(row["companion_ticket_id"])}, row["updated_at"]
    stamp = {k: v.isoformat(timespec="microseconds") for k, v in row.items() if isinstance(v, datetime)}
    if kind == "events":
        body = {"ticket_id": hide(row["ticket_id"]), "event_type": row["event_type"], "location": row["location"]} | stamp
        return f"{body['ticket_id']}|{body['event_type']}|{body['occurred_at']}", body, None
    if row["exit_id"] not in plan.doors:
        raise Wrong([("exit_id", f"không có lối ra {row['exit_id']}, chỉ có: {', '.join(plan.doors)}")])
    if row["end_time"] <= row["start_time"]:
        raise Wrong([("end_time", "phải sau giờ ở cột start_time")])
    return f"{row['exit_id']}|{stamp['start_time']}", {k: row[k] for k in ("exit_id", "count_in", "count_out")} | stamp, row["updated_at"]


class Wrong(ValueError):
    """args[0]: [(cột, lý do)]"""

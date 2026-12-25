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
from .simulation import stand_of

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
    "ve": {"ma_ve": text(64), "khu": text(130, False), "khoi": whole, "hang": whole, "so_ghe": whole,
           "loai_ve": one_of(*counting.KINDS), "hang_ve": one_of("", *counting.CLASSES, default=""),
           "ho_tro": one_of(*counting.NEEDS, default=""), "ma_ve_di_kem": text(64, False),
           "trang_thai": one_of("ban", "huy", default="ban"), "cap_nhat": edited},
    "su_kien": {"ma_ve": text(64), "loai": one_of(*counting.EVENTS), "thoi_gian": moment, "diem": text(20, False)},
    "camera": {"loi_ra": text(130), "tu": moment, "den": moment, "vao": whole, "ra": whole, "cap_nhat": edited},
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
                    area=a["code"], idx=i, khu=a["code"] if len(zones) == 1 else f"{a['code']} {zone}", hang_ve=zones[zone])
            for door in stand_of(version.spec).exits:
                self.doors[f"{a['code']}-{door}"] = (a["code"], door)

    def report(self) -> dict:
        """Danh sách ghế và lối ra chuẩn, để nơi gửi nạp vào bảng khu và ghe."""
        sizes = Counter((s.khu, s.hang_ve) for s in self.seats.values())
        return {"khu": [{"ten": k, "hang_ve": h, "tong_ghe": n} for (k, h), n in sizes.items()],
                "ghe": [{"khu": s.khu, "hang_ve": s.hang_ve, "khoi": b, "hang": r, "so_ghe": n} for (b, r, n), s in self.seats.items()],
                "loi_ra": [{"loi_ra": d, "khu": a} for d, (a, _) in self.doors.items()]}


def day_start(item: Intake) -> datetime:
    return datetime.combine(date.fromisoformat(item.day), datetime.min.time(), LOCAL)


def minute(item: Intake, at: str) -> int:
    return int((datetime.fromisoformat(at) - day_start(item)).total_seconds() // 60)


def clean(item: Intake, plan: Plan, kind: str, raw: dict) -> tuple[str, dict, float | None]:
    """Một dòng thô thành (khóa, nội dung lưu, giờ cập nhật). Sai thì báo mọi ô sai của dòng đó."""
    row, wrong = {}, []
    columns = COLUMNS[kind]
    if kind == "ve" and raw.get("trang_thai") == "huy":  # hủy vé chỉ cần mã vé
        columns = {c: columns[c] for c in ("ma_ve", "trang_thai", "cap_nhat")}
    for name, read in columns.items():
        try:
            row[name] = read(raw.get(name))
        except ValueError as e:
            wrong.append((name, str(e)))
    first, last = day_start(item), day_start(item) + timedelta(days=DAYS)
    for name in ("thoi_gian", "tu", "den"):
        if name in row and not first <= row[name] < last:
            wrong.append((name, f"“{raw[name]}” ngoài thời gian của trận, đợt này nhận từ {first:%d/%m/%Y} tới hết ngày hôm sau, giờ Việt Nam"))
    if wrong:
        raise Wrong(wrong)

    def hide(code):
        return hmac.new(item.salt.encode(), code.encode(), hashlib.sha256).hexdigest()[:32] if code else ""
    if kind == "ve":
        if row["trang_thai"] == "huy":
            return hide(row["ma_ve"]), {"huy": True}, row["cap_nhat"]
        seat = plan.seats.get((row["khoi"], row["hang"], row["so_ghe"]))
        if seat is None:
            raise Wrong([("so_ghe", f"không có ghế khối {row['khoi']}, hàng {row['hang']}, ghế {row['so_ghe']}")])
        if row["khu"] not in ("", seat.khu):
            raise Wrong([("khu", f"ghế này thuộc khu {seat.khu}, không phải {row['khu']}")])
        if row["hang_ve"] not in ("", seat.hang_ve):
            raise Wrong([("hang_ve", f"vé hạng {row['hang_ve']} nhưng ghế thuộc hạng {seat.hang_ve}")])
        return hide(row["ma_ve"]), {k: row[k] for k in ("khoi", "hang", "so_ghe", "loai_ve", "ho_tro")} | {
            "di_kem": hide(row["ma_ve_di_kem"])}, row["cap_nhat"]
    stamp = {k: v.isoformat(timespec="microseconds") for k, v in row.items() if isinstance(v, datetime)}
    if kind == "su_kien":
        body = {"ve": hide(row["ma_ve"]), "loai": row["loai"], "diem": row["diem"]} | stamp
        return f"{body['ve']}|{body['loai']}|{body['thoi_gian']}", body, None
    if row["loi_ra"] not in plan.doors:
        raise Wrong([("loi_ra", f"không có lối ra {row['loi_ra']}, chỉ có: {', '.join(plan.doors)}")])
    if row["den"] <= row["tu"]:
        raise Wrong([("den", "phải sau giờ ở cột tu")])
    return f"{row['loi_ra']}|{stamp['tu']}", {k: row[k] for k in ("loi_ra", "vao", "ra")} | stamp, row["cap_nhat"]


class Wrong(ValueError):
    """args[0]: [(cột, lý do)]"""

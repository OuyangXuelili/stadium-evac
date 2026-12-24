"""Đầu vào chuẩn của một trận: vé, sự kiện, camera của mọi khu gửi chung một chỗ, bằng một khóa.

Tên cột theo bảng dữ liệu khách (khu, ghe, khach, ve, su_kien). Dòng gửi sau thay dòng gửi trước nên đổi ghế, hủy vé, sửa số
camera chỉ cần gửi lại. Lúc chốt thì tách theo khu rồi đi tiếp như mọi lần chốt số người khác (headcount.py, dataset.py).

Nhận: vé, sự kiện, camera theo mã khu và mã ghế. Trả: dòng sai kèm lý do, số người từng khu, lần chốt của từng khu."""
import hashlib
import hmac
import secrets
from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta, timezone
from time import time
from types import SimpleNamespace

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.dialects import postgresql, sqlite

from db import Area, Headcount, Intake, IntakeRow, Option, Scenario, Seat, Stand, StandVersion

from . import dataset, headcount as counting
from .auth import audit, digest, require
from .simulation import stand_of
from .workflow import Workflow, check

BATCH = 10_000  # số dòng tối đa mỗi lượt gửi, đủ cho cả danh sách vé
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


# Mở đợt, khóa

def view(item: Intake) -> dict:
    return {"id": item.id, "ten": item.name, "ngay": item.day, "khu": [a["code"] for a in item.areas], "mo_luc": item.opened,
            "dong_luc": item.closed, "nhan_luc": item.touched}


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
    keys = {"khoa_ghi": secrets.token_urlsafe(32), "khoa_doc": secrets.token_urlsafe(32)}
    item = Intake(organization_id=w.org, author_id=w.actor.user_id, name=name, day=day.isoformat(), areas=product_areas(w),
                  opened=time(), salt=secrets.token_hex(32), write_key=digest(keys["khoa_ghi"]), read_key=digest(keys["khoa_doc"]))
    w.s.add(item)
    w.s.flush()
    audit(w.s, w.actor, "intake_open", item.id)
    return view(item) | keys


def replace_key(w, key: str, kind: str) -> dict:
    """Cấp khóa mới. Khóa cũ hết dùng được ngay."""
    item, fresh = w.find(Intake, key), secrets.token_urlsafe(32)
    require(w.actor, "engineer")
    setattr(item, {"ghi": "write_key", "doc": "read_key"}[kind], digest(fresh))
    audit(w.s, w.actor, "intake_key", item.id)
    return {f"khoa_{kind}": fresh}


def close(w, key: str) -> dict:
    item = w.find(Intake, key)
    require(w.actor, "engineer")
    if item.closed is None:
        item.closed = time()
        audit(w.s, w.actor, "intake_close", item.id)
    return view(item)


def intakes(w) -> list[dict]:
    return [view(i) for i in w.s.scalars(w.query(Intake).order_by(Intake.opened.desc()))]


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
            issues += [{"dong": n, "cot": c, "ly_do": m} for c, m in e.args[0]]
            continue
        if whole_list and key in lines:
            issues.append({"dong": n, "cot": "ma_ve", "ly_do": f"mã vé đã có ở dòng {lines[key]}"})
            continue
        lines[key] = n
        good.append((key, body, at))
    if whole_list:
        # còn dòng sai thì chưa xét người đi kèm, vì vé kia có thể nằm ở chính dòng sai
        issues += [{"dong": lines[k], "cot": c, "ly_do": m} for k, c, m in trouble({k: b for k, b, _ in good}) if c == "so_ghe" or not issues]
    done = {"nhan": len(rows), "loi": issues, "cot_bo_qua": sorted({c for r in rows for c in r} - set(COLUMNS[kind])), "da_ghi": False}
    if whole_list and issues and not trial:
        return done

    now, count, fresh = time(), Counter(moi=0, sua=0, trung=0, cu_hon=0), {}
    before = stored(s, item, kind, None if whole_list else [k for k, _, _ in good])
    for key, body, at in good:
        old, stamp = fresh.get(key) or before.get(key), at or now
        if old and not whole_list and stamp < old[1]:
            count["cu_hon"] += 1  # bản đang giữ mới hơn
            continue
        count["moi" if old is None else "trung" if old[0] == body else "sua"] += 1
        if old is None or old[0] != body or at and at != old[1]:
            fresh[key] = (body, stamp)
    if whole_list:
        # giữ giờ cập nhật cũ, để vé xuất hiện lại trong lần gửi sau vẫn được nhận
        gone = {k: ({"huy": True}, at) for k, (body, at) in before.items() if k not in lines and not body.get("huy")}
        fresh, count["huy"] = fresh | gone, len(gone)
    if fresh:
        insert = (sqlite if s.bind.dialect.name == "sqlite" else postgresql).insert(IntakeRow)
        s.execute(insert.on_conflict_do_update(index_elements=["intake_id", "kind", "key"], set_={
            "body": insert.excluded.body, "updated": insert.excluded.updated}),
            [{"intake_id": item.id, "kind": kind, "key": k, "body": b, "updated": at} for k, (b, at) in fresh.items()])
    return done | count | {"da_ghi": bool(good)}


# Nhìn mọi vé, mọi khoảng đếm cùng lúc

def label(t: dict) -> str:
    return f"khối {t['khoi']}, hàng {t['hang']}, ghế {t['so_ghe']}"


def live(tickets: dict[str, dict]) -> dict[str, dict]:
    return {k: t for k, t in tickets.items() if not t.get("huy")}


def trouble(tickets: dict[str, dict]) -> list[tuple[str, str, str]]:
    """[(khóa của vé, cột, lý do)]: hai vé một ghế, hoặc vé đi kèm không tồn tại."""
    found, taken = [], {}
    for k, t in live(tickets).items():
        if taken.setdefault((t["khoi"], t["hang"], t["so_ghe"]), k) != k:
            found.append((k, "so_ghe", f"{label(t)} đang có hai vé"))
        if t["di_kem"] == k:
            found.append((k, "ma_ve_di_kem", f"vé ở {label(t)} ghi đi kèm với chính nó"))
        elif t["di_kem"] and t["di_kem"] not in tickets:
            found.append((k, "ma_ve_di_kem", f"vé ở {label(t)} ghi đi kèm một vé không có trong danh sách"))
    return found


def overlaps(counts: list[dict]) -> list[str]:
    """Hai khoảng đếm chồng giờ ở cùng một lối sẽ tính người hai lần. Khoảng đã sửa về 0 thì bỏ qua."""
    found, last = [], {}
    for c in sorted((c for c in counts if c["vao"] or c["ra"]), key=lambda c: c["tu"]):
        before = last.get(c["loi_ra"])
        if before and c["tu"] < before["den"]:
            found.append(f"Lối {c['loi_ra']}: khoảng bắt đầu {hour(c['tu'])} chồng lên khoảng bắt đầu {hour(before['tu'])}")
        if not before or c["den"] > before["den"]:
            last[c["loi_ra"]] = c
    return found


def hour(at: str) -> str:
    return f"{datetime.fromisoformat(at).astimezone(LOCAL):%H:%M:%S ngày %d/%m}"


def pairs(tickets: dict[str, dict], area) -> tuple[dict[str, str], list[str]]:
    """Mô phỏng chỉ ghép được hai người một cặp, ngồi cùng khu. Ưu tiên người cần hỗ trợ, rồi trẻ em. Phần còn lại ghi thành ghi chú."""
    mate, left = {}, Counter()
    here = live(tickets)
    order = sorted((k for k, t in here.items() if t["di_kem"]), key=lambda k: (
        not here[k]["ho_tro"], here[k]["loai_ve"] != "tre_em", here[k]["khoi"], here[k]["hang"], here[k]["so_ghe"]))
    for k in order:
        other = here[k]["di_kem"]
        if mate.get(k) == other:
            continue
        if other not in here:
            left["đi kèm một vé đã hủy"] += 1
        elif area(here[k]) != area(here[other]):
            left["đi kèm một vé ở khu khác"] += 1
        elif k in mate or other in mate:
            left["đi kèm một người đã có cặp"] += 1
        else:
            mate[k], mate[other] = other, k
    return mate, [f"{n} vé {why}, mô phỏng như người đi một mình" for why, n in left.items()]


def timeline(item: Intake, events: list[dict]) -> dict[str, dict]:
    """{vé: {"gate": (cổng, phút) hoặc None, "events": [(phút, loại)], "last": sự kiện ở ghế mới nhất}}.
    Trong cùng một phút chỉ giữ việc cuối cùng ở ghế, vì bảng lưu tính theo phút."""
    found = defaultdict(lambda: {"gate": None, "events": set(), "seat": {}, "last": None})
    for e in sorted(events, key=lambda e: (e["thoi_gian"], counting.EVENTS.index(e["loai"]))):
        one, at = found[e["ve"]], minute(item, e["thoi_gian"])
        if e["loai"] == "quet_ve":
            one["gate"] = one["gate"] or (e["diem"] or None, at)
        elif e["loai"] == "quet_mat":
            one["events"].add((at, "quet_mat"))
        else:
            one["seat"][at] = one["last"] = e["loai"]
    return {k: {"gate": v["gate"], "last": v["last"], "events": sorted({*v["events"], *v["seat"].items()})} for k, v in found.items()}


def everything(s, item: Intake) -> tuple[dict[str, dict], list[dict], list[dict]]:
    tickets, events, counts = ({k: b for k, (b, _) in stored(s, item, kind).items()} for kind in COLUMNS)
    return tickets, list(events.values()), list(counts.values())


def problems(tickets: dict[str, dict], counts: list[dict]) -> list[str]:
    return [m[0].upper() + m[1:] for _, _, m in trouble(tickets)] + overlaps(counts)


def status(s, item: Intake, plan: Plan) -> dict:
    """Đang có gì, tính tới lúc này. can_sua khác rỗng thì chưa chốt được."""
    tickets, events, counts = everything(s, item)
    here, seen = live(tickets), timeline(item, events)
    areas = {code: {"khu": code, "ve": 0, "da_vao": 0, "o_ghe": 0, "roi_ghe": 0, "camera": None} for code in plan.areas}
    for k, t in here.items():
        one, been = areas[plan.seats[t["khoi"], t["hang"], t["so_ghe"]].area], seen.get(k)
        one["ve"] += 1
        one["da_vao"] += been is not None
        one["o_ghe"] += been is not None and been["last"] == "vao_ghe"
        one["roi_ghe"] += been is not None and been["last"] == "roi_ghe"
    for c in counts:
        one = areas[plan.doors[c["loi_ra"]][0]]
        one["camera"] = (one["camera"] or 0) + c["vao"] - c["ra"]
    return view(item) | {
        "ve": len(here), "ve_huy": len(tickets) - len(here), "su_kien": len(events), "camera": len(counts),
        "su_kien_moi_nhat": hour(max(e["thoi_gian"] for e in events)) if events else None,
        "vao_san_khong_co_ve": len(seen.keys() - here.keys()), "theo_khu": list(areas.values()), "can_sua": problems(tickets, counts)}


def trial(s, item: Intake, plan: Plan, parts: dict[str, list[dict] | None]) -> dict:
    """Chạy đúng phần nhận thật rồi bỏ hết, để biết trước dòng nào sai và số người ra bao nhiêu."""
    got = {kind: receive(s, item, plan, kind, rows, kind == "ve", True) for kind, rows in parts.items() if rows}
    after = status(s, item, plan)
    s.rollback()
    for one in got.values():
        one["da_ghi"] = False
    return {"dat": not after["can_sua"] and not any(one["loi"] for one in got.values()), **{k: got.get(k) for k in COLUMNS}, "sau_khi_nhan": after}


# Chốt số người và trả kết quả

def settle(w, key: str, name: str) -> dict:
    """Chốt số người từng khu từ dữ liệu đã nhận tới lúc này. Đợt nhận vẫn mở, chốt được nhiều lần."""
    item = w.find(Intake, key)
    require(w.actor, "engineer")
    plan = Plan(w.s, item.areas)
    for a in item.areas:
        version = w.find(StandVersion, a["version_id"])
        check(w.find(Stand, version.stand_id).current_id == version.id, f"Mặt bằng khu {a['code']} đã đổi, hãy mở đợt nhận mới rồi gửi lại")
    tickets, events, counts = everything(w.s, item)
    counts = [c for c in counts if c["vao"] or c["ra"]]  # khoảng đã sửa về 0 là đã bỏ, không phải đếm được 0 người
    if not live(tickets):
        counting.bad("Chưa nhận được vé nào")
    if not events:
        counting.bad("Chưa nhận được sự kiện nào")
    if wrong := problems(tickets, counts):
        more = len(wrong) - counting.SHOWN
        counting.bad("; ".join(wrong[:counting.SHOWN]) + (f"; và {more} lỗi khác" if more > 0 else ""))

    def area(t):
        return plan.seats[t["khoi"], t["hang"], t["so_ghe"]].area
    seen, strange = timeline(item, events), len({e["ve"] for e in events} - live(tickets).keys())
    mate, notes = pairs(tickets, area)
    if strange:
        notes.append(f"{strange} mã trong sự kiện không có vé hoặc vé đã hủy, đã bỏ qua")
    done, empty = [], []
    for code, a in plan.areas.items():
        sold = {k: {"seat": plan.seats[t["khoi"], t["hang"], t["so_ghe"]].idx, "mate": mate.get(k),
                    "group": counting.NEEDS[t["ho_tro"]] or counting.KINDS[t["loai_ve"]]}
                for k, t in sorted(live(tickets).items(), key=lambda x: (x[1]["khoi"], x[1]["hang"], x[1]["so_ghe"])) if area(t) == code}
        table = counting.anonymous(sold, {k: v["gate"] for k, v in seen.items() if v["gate"]}, {k: v["events"] for k, v in seen.items()})
        if not any(t["scanned"] for t in table):
            empty.append(code)
            continue
        into, out = Counter(), Counter()
        for c in counts:
            if plan.doors[c["loi_ra"]][0] == code:
                cell = counting.clock(minute(item, c["tu"])), plan.doors[c["loi_ra"]][1]
                into[cell] += c["vao"]  # bảng lưu tính theo phút, cùng phút thì cộng lại
                out[cell] += c["ra"]
        seats = [{"at": at, "door": d, "count_in": n, "count_out": out[at, d]} for (at, d), n in into.items()]
        version = w.find(StandVersion, a["version_id"])
        built = stand_of(version.spec)
        try:
            found = counting.compare(built, table, seats, notes)
        except HTTPException as e:
            counting.bad(f"Khu {code}: {e.detail}")
        found["files"] = [{"kind": kind, "sha256": counting.fingerprint(rows), "lines": len(rows)} for kind, rows in (
            ("tickets", table), ("events", [e for e in events if e["ve"] in sold]), ("camera", seats)) if rows]
        head = Headcount(organization_id=w.org, version_id=version.id, author_id=w.actor.user_id, name=f"{name}, khu {code}"[:120],
                         source="api", created=time(), notes=[], chosen=None, intake_id=item.id)
        w.save_count(head, found, built)
        w.s.flush()
        audit(w.s, w.actor, "headcount", head.id)
        done.append({"khu": code} | w.headcount(head))
    if not done:
        counting.bad("Không có vé nào khớp với sự kiện đã nhận")
    return {"da_chot": done, "chua_co_nguoi": empty}


def heads_of(w, item: Intake) -> list[Headcount]:
    return list(w.s.scalars(w.query(Headcount).where(Headcount.intake_id == item.id).order_by(Headcount.created)))


def settled(w, key: str) -> list[dict]:
    item = w.find(Intake, key)
    code = {a["version_id"]: a["code"] for a in item.areas}
    return [{"khu": code[h.version_id]} | w.headcount(h) for h in heads_of(w, item)]


def reader(s, item: Intake) -> Workflow:
    """Xem như tài khoản chỉ đọc: phiếu phân luồng chưa duyệt thì không thấy."""
    return Workflow(s, SimpleNamespace(id=None, user_id=None, organization_id=item.organization_id, role="viewer"))


def results(s, item: Intake) -> list[dict]:
    """Mọi lần chốt của đợt này, kịch bản dùng nó, và kết quả từng phương án."""
    w, code = reader(s, item), {a["version_id"]: a["code"] for a in item.areas}
    heads = heads_of(w, item)
    scenarios = list(s.scalars(w.query(Scenario).where(Scenario.headcount_id.in_([h.id for h in heads])).order_by(Scenario.name)))
    options = defaultdict(list)
    for o in w.describe_many(w.query(Option).where(Option.scenario_id.in_([i.id for i in scenarios])).order_by(Option.created)):
        times = (o["stats"] or {}).get("total_time")
        options[o["scenario_id"]].append({
            "id": o["id"], "cach_di": o["request"]["mode"], "so_nguoi": o["people"], "ket_luan": o["verdict"]["state"],
            "loi_cu": o["old_core"], "thoi_gian": times and {"trung_binh": times["mean"], "nhanh_nhat": times["min"], "cham_nhat": times["max"]},
            "luot": [{"id": r["id"], "seed": r["seed"], "trang_thai": r["status"], "con_lai": r["remaining"],
                      "thoi_gian": (r["summary"] or {}).get("total_time")} for r in o["runs"]]})
    return [{"khu": code[h.version_id], "id": h.id, "ten": h.name, "so_nguoi": sum((h.groups or {}).values()) if h.chosen else None,
             "nhom": h.groups, "ghi_chu": h.notes,
             "kich_ban": [{"id": i.id, "ten": i.name, "cua_bi_chan": i.blocked, "so_nguoi": i.people, "phuong_an": options[i.id]}
                          for i in scenarios if i.headcount_id == h.id]} for h in heads]


def frames(s, item: Intake, run: str) -> bytes:
    mine = {r["id"] for h in results(s, item) for i in h["kich_ban"] for o in i["phuong_an"] for r in o["luot"]}
    if run not in mine:
        raise HTTPException(404, "Đợt nhận này không có lượt chạy đó")
    return reader(s, item).frames(run)

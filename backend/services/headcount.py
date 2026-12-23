"""Chốt số khán giả từ vé, lượt quét cổng và camera. Quy tắc ở docs/dem-nguoi.md"""
import csv
import io
from collections import Counter
from random import Random

from fastapi import HTTPException

from evac.audience import SPEEDS, by_share, seat_labels
from evac.stand import Stand

TOLERANCE = 0.05
MAX_CSV = 2 * 1024 * 1024
KINDS = {"nguoi_lon": "adult", "nguoi_tre": "young", "nguoi_gia": "older", "tre_em": "child"}
NEEDS = {"": None, "di_kem": "assisted", "xe_lan": "wheelchair"}
FILES = {
    "tickets": ("vé", ("ma_ve", "khoi", "hang", "ghe", "loai_ve", "ho_tro", "ma_ve_di_kem")),
    "gate": ("quét cổng", ("ma_ve", "cong", "gio")),
    "camera": ("camera", ("gio", "loi_ra", "vao", "ra")),
}


def bad(message: str):
    raise HTTPException(422, message)


def rows(kind: str, data: bytes) -> list[dict]:
    name, columns = FILES[kind]
    if len(data) > MAX_CSV:
        bad(f"File {name} lớn hơn 2 MB")
    try:
        reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
        missing = [c for c in columns if c not in (reader.fieldnames or [])]
        table = [{c: (r.get(c) or "").strip() for c in columns} for r in reader]
    except (UnicodeDecodeError, csv.Error):
        bad(f"File {name} không đọc được. Hãy lưu dạng CSV UTF-8.")
    if missing:
        bad(f"File {name} thiếu cột: {', '.join(missing)}")
    if not table:
        bad(f"File {name} không có dòng nào")
    return table


def number(text: str, where: str) -> int:
    if not text.isascii() or not text.isdigit():
        bad(f"{where}: “{text}” không phải số nguyên từ 0 trở lên")
    return int(text)


def read_tickets(stand: Stand, data: bytes) -> dict[str, dict]:
    """{mã vé: {seat, group, mate}}. mate là mã vé của người đi cùng."""
    place = {label: i for i, label in enumerate(seat_labels(stand))}
    tickets, used = {}, set()
    for n, r in enumerate(rows("tickets", data), 2):
        where = f"File vé, dòng {n}"
        key = tuple(number(r[c], where) for c in ("khoi", "hang", "ghe"))
        if key not in place:
            bad(f"{where}: không có ghế khối {key[0]}, hàng {key[1]}, ghế {key[2]}")
        if not r["ma_ve"] or r["ma_ve"] in tickets or key in used:
            bad(f"{where}: mã vé hoặc ghế bị trùng, hoặc thiếu mã vé")
        if r["loai_ve"] not in KINDS or r["ho_tro"] not in NEEDS:
            bad(f"{where}: loại vé hoặc loại hỗ trợ không đúng")
        used.add(key)
        tickets[r["ma_ve"]] = {"seat": place[key], "group": NEEDS[r["ho_tro"]] or KINDS[r["loai_ve"]],
                               "mate": r["ma_ve_di_kem"] or None}
    for code, t in list(tickets.items()):
        if not t["mate"]:
            continue
        other = tickets.get(t["mate"])
        if other is None or t["mate"] == code:
            bad(f"Vé {code}: không có vé của người đi kèm")
        if other["mate"] not in (None, code):
            bad(f"Vé {t['mate']}: đi kèm nhiều hơn một người")
        other["mate"] = code
    return tickets


def count(stand: Stand, tickets: bytes, gate: bytes | None, camera: bytes | None) -> dict:
    """Đối chiếu các nguồn. Lệch quá ngưỡng thì chosen để trống, chờ người phụ trách chọn."""
    sold = read_tickets(stand, tickets)
    notes, inside = [], sold
    if gate:
        scans = Counter(r["ma_ve"] for r in rows("gate", gate))
        if unknown := [c for c in scans if c not in sold]:
            notes.append(f"{len(unknown)} mã quét ở cổng không có trong file vé, đã bỏ qua")
        if again := sum(n > 1 for n in scans.values()):
            notes.append(f"{again} vé bị quét nhiều lần, chỉ tính một lần")
        inside = {c: t for c, t in sold.items() if c in scans}
        if not inside:
            bad("Không có vé nào trong file quét cổng khớp với file vé")
    else:
        notes.append("Chưa có dữ liệu quét cổng, lấy theo số vé đã bán")
    seen = None
    if camera:
        table = rows("camera", camera)
        seen = sum(number(r["vao"], "File camera") - number(r["ra"], "File camera") for r in table)
        if not 0 < seen <= len(stand.seats):
            bad(f"Camera đếm được {seen} người, không hợp lý với khán đài {len(stand.seats)} chỗ")
    else:
        notes.append("Không có số đếm camera, chưa đối chiếu được")
    gap = None if seen is None else (seen - len(inside)) / len(inside)
    return {"sold": len(sold), "scanned": len(inside) if gate else None, "camera": seen, "gap": gap,
            "notes": notes, "tickets": anonymous(inside),
            "chosen": "tickets" if gap is None else "camera" if abs(gap) <= TOLERANCE else None}


def anonymous(tickets: dict[str, dict]) -> list:
    """Thay mã vé bằng số thứ tự, để không lưu mã vé."""
    order = {c: str(i) for i, c in enumerate(tickets)}
    return [[order[c], t | {"mate": order.get(t["mate"])}] for c, t in tickets.items()]


def settle(stand: Stand, tickets, target: int | None, seed: int = 1) -> list[dict]:
    """Danh sách khán giả sau khi chốt. target: số người theo camera; bỏ trống = dùng mọi vé.
    Không giữ lại mã vé."""
    here, rng = dict(tickets), Random(seed)
    if target is not None and target < len(here):
        # giữ người cần hỗ trợ và mọi cặp, để trẻ em không bị bỏ lại một mình
        keep = {c for c, t in here.items() if t["group"] in ("assisted", "wheelchair") or t["mate"] in here}
        spare = sorted(c for c in here if c not in keep)
        for c in rng.sample(spare, min(len(spare), len(here) - target)):
            del here[c]
    people = [{"seat": t["seat"], "group": t["group"],
               "mate": here[t["mate"]]["seat"] if t["mate"] in here else None} for t in here.values()]
    if target is not None and target > len(here):
        taken = {p["seat"] for p in people}
        empty = [i for i in range(len(stand.seats)) if i not in taken]
        people += [{"seat": i, "group": "adult", "mate": None} for i in rng.sample(empty, target - len(here))]
    return sorted(people, key=lambda p: p["seat"])


def full(stand: Stand) -> list[dict]:
    return [{"seat": p.seat, "group": p.group, "mate": p.mate} for p in by_share(stand)]


def walkers(people: list[dict]) -> list[dict]:
    """Người được mô phỏng. Người dùng xe lăn và người đi kèm ở lại chờ nhân viên, vì mặt bằng
    chưa có khu xe lăn và lối không bậc."""
    out = {p["seat"] for p in people if p["group"] == "wheelchair"}
    out |= {p["mate"] for p in people if p["seat"] in out and p["mate"] is not None}
    return [p for p in people if p["seat"] not in out]


def group_sizes(people: list[dict]) -> dict[str, int]:
    found = Counter(p["group"] for p in people)
    return {g: found[g] for g in (*SPEEDS, "wheelchair") if found[g]}


def sample(stand: Stand, wrong_camera: bool = False) -> dict[str, bytes]:
    """Ba file giả lập: bán 97% vé, 3% người mua không đến, camera đếm hụt 1% (hoặc 10%)."""
    rng = Random(2026)
    labels, total = seat_labels(stand), len(stand.seats)
    seats = sorted(rng.sample(range(total), round(total * 0.97)))
    code = {s: f"V{n:05}" for n, s in enumerate(seats, 1)}
    ticket_type = {v: k for k, v in KINDS.items()}
    ve = [[code[p.seat], *labels[p.seat], ticket_type.get(p.group, "nguoi_lon"),
           "di_kem" if p.group == "assisted" else "", code.get(p.mate, "")] for p in by_share(stand, seats, 2026)]
    late = {v[0] for v in rng.sample([v for v in ve if not v[6]], round(len(ve) * 0.03))}
    came = [v for v in ve if v[0] not in late]
    quet = [[v[0], f"C{rng.randint(1, 4)}", f"{18 + m // 60}:{m % 60:02}"] for v in came for m in [rng.randint(0, 89)]]
    exits = sorted(stand.exits, key=int)
    seen = round(len(came) * (0.9 if wrong_camera else 0.99))
    share = Counter(v[1] for v in came)
    into = [round(seen * share[int(e)] / len(came)) for e in exits] if stand.tunnels else [seen // len(exits)] * len(exits)
    into[-1] += seen - sum(into)
    camera = [["19:30", e, n + 12, 12] for e, n in zip(exits, into)]

    def table(kind, data):
        out = io.StringIO()
        csv.writer(out, lineterminator="\r\n").writerows([FILES[kind][1], *data])
        return ("\ufeff" + out.getvalue()).encode()
    return {"tickets": table("tickets", ve), "gate": table("gate", quet), "camera": table("camera", camera)}

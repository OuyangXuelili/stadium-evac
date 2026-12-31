"""Chốt số khán giả từ vé, lượt quét cổng và camera. Quy tắc ở docs/dem-nguoi.md

Nhận: ba bảng vé, quét cổng, camera. Trả: số người từng khối, chỗ lệch, danh sách khán giả."""
import csv
import hashlib
import io
import json
import re
from collections import Counter
from random import Random

from fastapi import HTTPException

from evac.audience import GROUPS, SHARES, SPEEDS, by_share, seat_labels
from evac.layout.stand import Stand
from evac.layout.wheelchair import places

TOLERANCE = 0.05
MAX_CSV = 2 * 1024 * 1024
KINDS = ("adult", "young", "older", "child")  # nhóm tuổi ghi trên vé
NEEDS = ("", "assisted", "wheelchair")
FILES = {
    "tickets": ("vé", ("ticket_id", "block", "row", "seat_number", "age_group", "support", "companion_ticket_id")),
    "gate": ("quét cổng", ("ticket_id", "gate", "time")),
    "camera": ("camera", ("time", "exit_id", "count_in", "count_out")),
    "events": ("sự kiện", ("ticket_id", "event_type", "time")),
}
EVENTS = ("ticket_scan", "face_scan", "seat_enter", "seat_leave")  # cũng là thứ tự trong cùng một phút


CLASSES = ("vip", "standard", "wheelchair")
CLOCK = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
SHOWN = 5  # số lỗi ghi trong câu báo; danh sách đủ nằm ở Rejected.issues


def bad(message: str):
    raise HTTPException(422, message)


class Rejected(HTTPException):
    """File có dòng sai. Giữ mọi lỗi để người dùng sửa một lần."""

    def __init__(self, issues: list[dict]):
        self.issues = issues
        text = "; ".join(f"File {FILES[i['file']][0]}, dòng {i['line']}: {i['message']}" for i in issues[:SHOWN])
        super().__init__(422, text + (f"; và {len(issues) - SHOWN} lỗi khác" if len(issues) > SHOWN else ""))


def rows(kind: str, data: bytes | list[dict], optional: tuple = ()) -> list[dict]:
    """data là file CSV, hoặc các dòng đã nhận qua API (xem feed.py)."""
    if isinstance(data, list):
        return data
    name, columns = FILES[kind]
    if len(data) > MAX_CSV:
        bad(f"File {name} lớn hơn 2 MB")
    try:
        reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
        head = reader.fieldnames or []
        missing = [c for c in columns if c not in head]
        table = [{c: (r.get(c) or "").strip() for c in (*columns, *(c for c in optional if c in head))} for r in reader]
    except (UnicodeDecodeError, csv.Error):
        bad(f"File {name} không đọc được. Hãy lưu dạng CSV UTF-8.")
    if missing:
        bad(f"File {name} thiếu cột: {', '.join(missing)}")
    if not table:
        bad(f"File {name} không có dòng nào")
    return table


def fingerprint(data: bytes | list[dict]) -> str:
    return hashlib.sha256(data if isinstance(data, bytes) else json.dumps(data, sort_keys=True).encode()).hexdigest()


def number(text: str) -> int | None:
    return int(text) if text.isascii() and text.isdigit() and len(text) < 7 else None


def read_tickets(stand: Stand, data: bytes, issues: list[dict], classes: list[str] | None = None) -> dict[str, dict]:
    """{mã vé: {seat, group, mate}}. mate là mã vé của người đi cùng. Dòng sai thì ghi vào issues.
    classes: loại chỗ của từng ghế, để bắt vé bán sai khu khi file có cột seat_class."""
    place = {label: i for i, label in enumerate(seat_labels(stand))}
    tickets, used, lines = {}, {}, {}
    for n, r in enumerate(rows("tickets", data, ("seat_class",)), 2):
        found = []
        key = tuple(number(r[c]) for c in ("block", "row", "seat_number"))
        seat, code, sold_as = place.get(key), r["ticket_id"], r.get("seat_class")
        if None in key:
            found.append("khối, hàng, ghế phải là số nguyên")
        elif seat is None:
            found.append(f"không có ghế khối {key[0]}, hàng {key[1]}, ghế {key[2]}")
        elif seat in used:
            found.append(f"ghế này đã có vé ở dòng {used[seat]}")
        if not code:
            found.append("thiếu mã vé")
        elif code in lines:
            found.append(f"mã vé đã có ở dòng {lines[code]}")
        if r["age_group"] not in KINDS:
            found.append(f"loại vé “{r['age_group']}” không đúng")
        if r["support"] not in NEEDS:
            found.append(f"loại hỗ trợ “{r['support']}” không đúng")
        if sold_as and sold_as not in CLASSES:
            found.append(f"hạng vé “{sold_as}” không đúng")
        elif sold_as and classes and seat is not None and sold_as != classes[seat]:
            found.append(f"vé hạng {sold_as} nhưng ghế thuộc khu {classes[seat]}")
        issues += [{"file": "tickets", "line": n, "message": m} for m in found]
        if seat is not None:
            used.setdefault(seat, n)
        if code:
            lines.setdefault(code, n)
        if not found:
            tickets[code] = {"seat": seat, "group": r["support"] or r["age_group"], "mate": r["companion_ticket_id"] or None}
    for code, t in list(tickets.items()):
        if not t["mate"]:
            continue
        other, problem = tickets.get(t["mate"]), None
        if t["mate"] == code or t["mate"] not in lines:
            problem = "không có vé của người đi kèm"
        elif other and other["mate"] not in (None, code):
            problem = f"người đi kèm ở dòng {lines[t['mate']]} đã đi với người khác"
        if problem:
            issues.append({"file": "tickets", "line": lines[code], "message": problem})
        elif other:
            other["mate"] = code
    return tickets


def minute(text: str) -> int:
    return int(text[:2]) * 60 + int(text[3:])


def clock(at: int) -> str:
    return f"{at // 60:02}:{at % 60:02}"


def read_gate(data: bytes, issues: list[dict]) -> tuple[dict[str, tuple], int]:
    """({mã vé: (cổng, phút) của lần quét đầu tiên}, số vé bị quét nhiều lần)."""
    gates, times = {}, Counter()
    for n, r in enumerate(rows("gate", data), 2):
        if not r["ticket_id"] or not CLOCK.fullmatch(r["time"]) or len(r["gate"]) > 20:
            issues.append({"file": "gate", "line": n, "message": "thiếu mã vé, tên cổng quá dài hoặc giờ không theo dạng 18:05"})
            continue
        gates.setdefault(r["ticket_id"], (r["gate"] or None, minute(r["time"])))
        times[r["ticket_id"]] += 1
    return gates, sum(n > 1 for n in times.values())


def read_events(data: bytes, issues: list[dict], entered: dict[str, int]) -> dict[str, list[tuple[int, str]]]:
    """{mã vé: [(phút, sự kiện)]} theo thứ tự giờ. entered: phút quét ở cổng, để bắt người ngồi vào ghế trước khi vào sân."""
    found = {}
    for n, r in enumerate(rows("events", data), 2):
        if not r["ticket_id"] or r["event_type"] not in EVENTS or not CLOCK.fullmatch(r["time"]):
            issues.append({"file": "events", "line": n, "message": "thiếu mã vé, tên sự kiện không đúng hoặc giờ không theo dạng 18:05"})
            continue
        found.setdefault(r["ticket_id"], []).append((minute(r["time"]), EVENTS.index(r["event_type"]), n))
    for code, seen in found.items():
        seen.sort()
        came = min([at for at, k, _ in seen if k < 2] + ([entered[code]] if code in entered else []), default=None)
        sitting, last = False, None
        for (at, k, n), before in zip(seen, [None, *seen]):
            problem = None
            if before and before[:2] == (at, k):
                problem = f"lặp lại dòng {before[2]}"
            elif k >= 2:
                if came is None or at < came:
                    problem = "có mặt ở ghế trước khi quét vào sân"
                elif sitting == (k == 2):
                    problem = "vào ghế hai lần liền mà chưa rời ghế" if sitting else "rời ghế khi chưa vào ghế"
                elif at == last:
                    problem = "vào và rời ghế trong cùng một phút"
                sitting, last = k == 2, at
            if problem:
                issues.append({"file": "events", "line": n, "message": problem})
        found[code] = [(at, EVENTS[k]) for at, k, _ in seen]
    return found


def read_camera(stand: Stand, data: bytes, issues: list[dict]) -> list[dict]:
    """Số vào, ra ở từng lối trong từng khoảng giờ."""
    table, seen = [], {}
    for n, r in enumerate(rows("camera", data), 2):
        key, into, out = (r["time"], r["exit_id"]), number(r["count_in"]), number(r["count_out"])
        if not CLOCK.fullmatch(r["time"]):
            message = "giờ không theo dạng 19:30"
        elif r["exit_id"] not in stand.exits:
            message = f"không có lối ra “{r['exit_id']}”"
        elif into is None or out is None:
            message = "số vào, số ra phải là số nguyên từ 0 trở lên"
        elif key in seen:
            message = f"trùng giờ và lối ra với dòng {seen[key]}"
        else:
            seen[key] = n
            table.append({"at": r["time"], "door": r["exit_id"], "count_in": into, "count_out": out})
            continue
        issues.append({"file": "camera", "line": n, "message": message})
    return table


def count(stand: Stand, tickets: bytes, gate: bytes | None, camera: bytes | None, classes: list[str] | None = None,
          events: bytes | None = None) -> dict:
    """Đối chiếu các nguồn. Lệch quá ngưỡng thì chosen để trống, chờ người phụ trách chọn."""
    issues, notes = [], []
    sold = read_tickets(stand, tickets, issues, classes)
    gates, again = read_gate(gate, issues) if gate else ({}, 0)
    happened = read_events(events, issues, {c: at for c, (_, at) in gates.items()}) if events else {}
    counts = read_camera(stand, camera, issues) if camera else []
    if issues:
        raise Rejected(issues)
    if gate:
        if unknown := [c for c in gates if c not in sold]:
            notes.append(f"{len(unknown)} mã quét ở cổng không có trong file vé, đã bỏ qua")
        if again:
            notes.append(f"{again} vé bị quét nhiều lần, chỉ tính một lần")
    if events and (unknown := [c for c in happened if c not in sold]):
        notes.append(f"{len(unknown)} mã trong file sự kiện không có trong file vé, đã bỏ qua")
    if not gate and not events:
        notes.append("Chưa có dữ liệu quét cổng, lấy theo số vé đã bán")
    table = anonymous(sold, gates if gate else None, happened if events else None)
    if not any(t["scanned"] for t in table):
        bad("Không có vé nào trong file quét cổng hoặc file sự kiện khớp với file vé")
    found = compare(stand, table, counts, notes)
    return found | {"scanned": found["scanned"] if gate or events else None,
                    "files": [{"kind": k, "sha256": fingerprint(d), "lines": len(rows(k, d))}
                              for k, d in (("tickets", tickets), ("gate", gate), ("camera", camera), ("events", events)) if d]}


def compare(stand: Stand, table: list[dict], counts: list[dict], notes: list[str]) -> dict:
    """So số vé đã vào với số camera đếm được."""
    inside, seen = sum(t["scanned"] for t in table), None
    if counts:
        seen = sum(r["count_in"] - r["count_out"] for r in counts)
        if not 0 < seen <= len(stand.seats):
            bad(f"Camera đếm được {seen} người, không hợp lý với khán đài {len(stand.seats)} chỗ")
    else:
        notes = [*notes, "Không có số đếm camera, chưa đối chiếu được"]
    gap = None if seen is None else (seen - inside) / inside
    return {"sold": len(table), "scanned": inside, "camera": seen, "gap": gap, "notes": notes, "tickets": table, "counts": counts,
            "chosen": "tickets" if gap is None else "camera" if abs(gap) <= TOLERANCE else None}


def anonymous(sold: dict[str, dict], gates: dict[str, tuple] | None, happened: dict[str, list] | None = None) -> list[dict]:
    """Thay mã vé bằng số thứ tự, để không lưu mã vé. Lượt quét ở cổng cũng thành một sự kiện ticket_scan."""
    order = {c: i for i, c in enumerate(sold)}
    known, gates, happened = gates is not None or happened is not None, gates or {}, happened or {}
    return [{"number": order[c], "seat": t["seat"], "group": t["group"], "mate": order.get(t["mate"]),
             "scanned": not known or c in gates or c in happened, "gate": gates.get(c, (None,))[0],
             "events": sorted({*happened.get(c, []), *([(gates[c][1], "ticket_scan")] if c in gates else [])})} for c, t in sold.items()]


def settle(stand: Stand, tickets: list[dict], target: int | None, seed: int = 1) -> list[dict]:
    """Danh sách khán giả sau khi chốt, lấy từ các vé đã vào sân. target: số người theo camera; bỏ trống = dùng mọi vé."""
    here, rng = {t["number"]: t for t in tickets if t["scanned"]}, Random(seed)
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


def mix(stand: Stand, counts: dict[str, int], fill: bool = False, classes: list[str] | None = None, seed: int = 1) -> list[dict]:
    """Đúng số người từng nhóm như đã đặt (chia nhóm tuổi, xe lăn, người cần đi kèm). fill: các ghế còn lại chia theo tỷ lệ bốn nhóm tuổi.
    Trẻ em, người cần đi kèm và người dùng xe lăn được xếp cạnh một người lớn; người lớn đó tính trong số người lớn."""
    if set(counts) - set(GROUPS) or any(n < 0 for n in counts.values()):
        bad("Nhóm người không đúng hoặc số người âm")
    counts = {g: counts.get(g, 0) for g in GROUPS}
    chair_seats = {i for i, c in enumerate(classes or []) if c == "wheelchair"}
    normal = [i for i in range(len(stand.seats)) if i not in chair_seats]
    if fill:
        rest = len(normal) - sum(n for g, n in counts.items() if g != "wheelchair")
        if rest < 0:
            bad(f"Đặt nhiều người hơn {len(normal)} ghế")
        exact = {g: rest * share for g, share in SHARES.items()}
        extra = {g: int(v) for g, v in exact.items()}
        for g in sorted(exact, key=lambda g: extra[g] - exact[g])[:rest - sum(extra.values())]:
            extra[g] += 1
        # người đi cùng ngồi trong khu xe lăn, ngoài số ghế thường
        counts = {g: n + extra.get(g, 0) + (counts["wheelchair"] if g == "adult" else 0) for g, n in counts.items()}
    needy = [g for g in ("wheelchair", "assisted", "child") for _ in range(counts[g])]
    if counts["adult"] < len(needy):
        bad(f"Cần ít nhất {len(needy)} người lớn để đi cùng trẻ em và người cần hỗ trợ")
    if not sum(counts.values()) or sum(counts.values()) > len(stand.seats):
        bad(f"Số người phải từ 1 đến {len(stand.seats)}")
    if counts["wheelchair"] and not chair_seats:
        bad("Mặt bằng chưa có khu xe lăn")
    rng, labels = Random(seed), seat_labels(stand)
    at, group, mate = {label: i for i, label in enumerate(labels)}, {}, {}
    order = {True: rng.sample(sorted(chair_seats), len(chair_seats)), False: rng.sample(normal, len(normal))}
    for kind in needy:
        zone = kind == "wheelchair"
        for i in order[zone]:
            b, r, n = labels[i]
            near = next((at[k] for k in ((b, r, n + 1), (b, r, n - 1))
                         if k in at and at[k] not in group and (at[k] in chair_seats) == zone), None)
            if i not in group and near is not None:
                group[i], group[near], mate[i], mate[near] = kind, "adult", near, i
                break
        else:
            bad("Không còn đủ hai ghế cạnh nhau cho các cặp đi cùng")
    left = [i for i in order[False] if i not in group]
    kinds = ["young"] * counts["young"] + ["older"] * counts["older"] + ["adult"] * (counts["adult"] - len(needy))
    if len(kinds) > len(left):
        bad("Không đủ ghế ngoài khu xe lăn")
    rng.shuffle(kinds)
    group |= dict(zip(left, kinds))
    return [{"seat": i, "group": group[i], "mate": mate.get(i)} for i in sorted(group)]


def walkers(people: list[dict]) -> list[dict]:
    """Người đi bộ được mô phỏng. Người dùng xe lăn và người đi kèm tính riêng, xem in_bays và left_waiting."""
    out = {p["seat"] for p in people if p["group"] == "wheelchair"}
    out |= {p["mate"] for p in people if p["seat"] in out and p["mate"] is not None}
    return [p for p in people if p["seat"] not in out]


def in_bays(stand: Stand, source: str, groups: dict, people: list[dict]) -> int | None:
    """Bao nhiêu xe lăn ở trong khoang của mặt bằng. None: đầy khoang, khi kín ghế hoặc không đặt số.
    Có file vé thì theo đúng số vé xe lăn, kể cả bằng 0; nhiều hơn số chỗ thì phần dư chờ nhân viên."""
    if not stand.bays or source == "full" or source == "mix" and "wheelchair" not in groups:
        return None
    asked = groups["wheelchair"] if source == "mix" else sum(p["group"] == "wheelchair" for p in people)
    return min(asked, places(stand))


def left_waiting(people: list[dict], chairs: int | None) -> list[dict]:
    """Người dùng xe lăn và người đi cùng không được mô phỏng: không có khoang, hoặc khoang hết chỗ."""
    riders = [p for p in people if p["group"] == "wheelchair"][chairs or 0:]
    out = {p["seat"] for p in riders} | {p["mate"] for p in riders if p["mate"] is not None}
    return [p for p in people if p["seat"] in out]


def group_sizes(people: list[dict]) -> dict[str, int]:
    found = Counter(p["group"] for p in people)
    return {g: found[g] for g in (*SPEEDS, "wheelchair") if found[g]}


def sample(stand: Stand, wrong_camera: bool = False, classes: list[str] | None = None) -> dict[str, bytes]:
    """Bốn file giả lập: bán 97% vé, 3% người mua không đến, camera đếm hụt 1% (hoặc 10%).
    Sự kiện: vào sân 18:00 đến 19:29, ngồi vào ghế sau 3 đến 12 phút, 8% rời ghế lúc 20:15 đến 20:20 rồi quay lại sau
    8 đến 15 phút. Hai người đi cùng luôn vào và rời ghế cùng lúc. Mọi con số ở đây là tự đặt để thử luồng."""
    rng = Random(2026)
    labels, total = seat_labels(stand), len(stand.seats)
    seats = sorted(rng.sample(range(total), round(total * 0.97)))
    code = {s: f"V{n:05}" for n, s in enumerate(seats, 1)}
    ve = [[code[p.seat], *labels[p.seat], p.group if p.group in KINDS else "adult",
           "assisted" if p.group == "assisted" else "", code.get(p.mate, ""), *([classes[p.seat]] if classes else [])] for p in by_share(stand, seats, 2026)]
    late = {v[0] for v in rng.sample([v for v in ve if not v[6]], round(len(ve) * 0.03))}
    came = [v for v in ve if v[0] not in late]
    quet = [[v[0], f"C{rng.randint(1, 4)}", f"{18 + m // 60}:{m % 60:02}"] for v in came for m in [rng.randint(0, 89)]]
    exits = sorted(stand.exits, key=int)
    seen = round(len(came) * (0.9 if wrong_camera else 0.99))
    share = Counter(v[1] for v in came)
    into = [round(seen * share[int(e)] / len(came)) for e in exits] if stand.tunnels else [seen // len(exits)] * len(exits)
    into[-1] += seen - sum(into)
    camera = [["19:30", e, n + 12, 12] for e, n in zip(exits, into)]

    life, log = Random(2027), []
    came_at = {q[0]: minute(q[2]) for q in quet}
    for v in came:
        mate = v[6] if v[6] in came_at else None
        log += [[v[0], "face_scan", clock(came_at[v[0]])]]
        if mate and mate < v[0]:
            continue  # đã ghi cùng người kia
        pair, sit = [v[0], *([mate] if mate else [])], max(came_at[c] for c in (v[0], mate or v[0])) + life.randint(3, 12)
        steps = [("seat_enter", sit)]
        if life.random() < 0.08:
            gone = 20 * 60 + 15 + life.randint(0, 5)
            steps += [("seat_leave", gone), ("seat_enter", gone + life.randint(8, 15))]
        log += [[c, kind, clock(at)] for c in pair for kind, at in steps]

    def table(kind, data, extra=()):
        out = io.StringIO()
        csv.writer(out, lineterminator="\r\n").writerows([(*FILES[kind][1], *extra), *data])
        return ("\ufeff" + out.getvalue()).encode()
    return {"tickets": table("tickets", ve, ("seat_class",) if classes else ()), "gate": table("gate", quet), "camera": table("camera", camera),
            "events": table("events", log)}

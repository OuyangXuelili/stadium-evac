"""Kết luận và phiếu của lượt chạy chung cả khán đài.

Kết luận dùng đúng acceptance.conclude như kịch bản một khu, xét từng khu theo mốc của khu đó; cả khán đài chỉ đạt khi khu nào cũng đạt.
Phiếu không tự nghĩ ra cách chia mới: mỗi dòng là lối mà khán giả của chỗ ngồi đó đã đi trong lượt mô phỏng, nhân viên hướng dẫn theo đúng như vậy.

Nhận: các lượt đã chạy, mặt bằng đã ghép. Trả: một kết luận chung, các dòng phân luồng, danh sách người cần giúp."""
from collections import Counter, defaultdict

from evac.audience import seat_labels
from evac.layout.join import Part
from evac.layout.stand import Stand

from .acceptance import MIN_RUNS, conclude

# xấu trước tốt sau: cả khán đài lấy kết luận của khu kém nhất
WORST = ["running", "stuck", "over", "failed", "few", "unsure", "done", "noted", "ok"]


def times_of(summary: dict) -> dict[str, float]:
    """Giờ ra hết của từng khu, đo như kịch bản một khu. last_out đọc từ khung hình nên sớm hơn đồng hồ của lõi chưa tới một giây; cộng bù phần đó.
    Lệch từ một giây trở lên là lượt chạy thêm để đợi người kẹt, không phải giờ ra của ai, nên không cộng.
    Khu có mốc tính tới chỗ xa hơn vạch ra thì dùng at_limit, giờ ước tính tới chỗ đó."""
    late = summary["total_time"] - max(a["last_out"] for a in summary["areas"].values())
    return {code: a.get("at_limit", a["last_out"]) + (late if 0 < late < 1 else 0.0) for code, a in summary["areas"].items() if a["people"]}


def judge(names: dict[str, str], runs: list[dict], spots: dict[str, list]) -> dict:
    """names: {mã khu: tên}. runs: trạng thái và summary từng lượt."""
    done = [r["summary"] for r in runs if r["status"] == "done" and r["summary"]]
    active = any(r["status"] in ("queued", "running") for r in runs)
    each = {}
    for code in names:
        mine = [d for d in done if d["areas"][code]["people"]]
        clear = [times_of(d)[code] for d in mine if not d["areas"][code]["remaining"]]
        if done and not mine:  # khu không có ai đi bộ
            continue
        limit = done[0]["areas"][code].get("limit") if done else None
        each[code] = conclude(clear, len(runs), len(mine) - len(clear), limit, active, spots.get(code) or [])
    state = min((v["state"] for v in each.values()), key=WORST.index)
    slow = max(each, key=lambda c: (each[c]["fit"] or {}).get("bound", 0))
    waiting = max((d["chairs_waiting"] for d in done), default=0)
    notes = [f"{names[c]}: {n[0].lower()}{n[1:]}" for c, v in each.items() for n in v["notes"]]
    if waiting:
        notes.append(f"{waiting} xe lăn phải chờ nhân viên tại khoang vì lối không bậc bị đóng, chưa tính là đã ra")
    if state == "ok" and notes:
        state = "noted"
    need = [v["fit"]["runs_needed"] for v in each.values() if v["fit"]]
    return {"state": state, "limit": each[slow]["limit"], "within": min((v["within"] for v in each.values() if v["within"] is not None), default=None),
            "count": min(v["count"] for v in each.values()), "needed": MIN_RUNS,
            "fit": each[slow]["fit"] and each[slow]["fit"] | {"runs_needed": max(need)},
            "checks": [c | {"name": f"{names[code]}: {c['name'][0].lower()}{c['name'][1:]}"} for code, v in each.items() for c in v["checks"]],
            "notes": notes, "areas": {c: v["state"] for c, v in each.items()}}


def guide(used, request: dict, stands: dict[str, Stand]) -> list[dict]:
    """Các dòng phân luồng. used: mặt bằng chung sau khi đã đóng các lối bị chặn, đúng bản lõi nhận.
    Các hàng liền nhau cùng đi một lối thì gộp một dòng. Vài người đi cùng người thân có thể theo lối khác, nên mỗi dòng ghi số người đúng lối."""
    lines = []
    for a in request["tier"]["areas"]:
        code, stand = a["code"], stands[a["code"]]
        part, labels = Part(code, None, a["x"], a["y"], a["turn"]), seat_labels(stand)
        seat = {_key(part.at(p)): i for i, p in enumerate(stand.seats)}
        rows: dict[tuple, Counter] = defaultdict(Counter)
        for p in used.nguoi:
            if p.than or p.khu.split("-")[0] != code or (i := seat.get(_key(p.cho))) is None:
                continue
            block, row, _ = labels[i]
            half = "trai" if stand.seats[i][0] < stand.lanes[block - 1] else "phai"
            rows[block, half, row][p.dich] += 1
        for block in sorted({b for b, _, _ in rows}):
            halves = {h: _runs({r: c for (b, k, r), c in rows.items() if b == block and k == h}) for h in ("trai", "phai")}
            halves = {h: parts for h, parts in halves.items() if parts}
            shape = [[(lo, hi, door) for lo, hi, door, *_ in parts] for parts in halves.values()]
            both = len(shape) == 2 and shape[0] == shape[1]
            for h, parts in list(halves.items())[:1] if both else halves.items():
                for k, (lo, hi, door, right, total) in enumerate(parts):
                    if both:
                        right, total = right + halves["phai"][k][3], total + halves["phai"][k][4]
                    whole = len(parts) == 1
                    lines.append({"area": code, "block": block, "half": None if both else h, "rows": None if whole else [lo, hi],
                                  "exit": door, "people": total, "other": total - right})
    return lines


def _key(p) -> tuple[float, float]:
    return round(p[0], 3), round(p[1], 3)


def _runs(rows: dict[int, Counter]) -> list[tuple]:
    """[(hàng đầu, hàng cuối, lối, số người đúng lối, số người)] cho các hàng liền nhau có cùng lối đông nhất."""
    found = []
    for row in sorted(rows):
        door, right = rows[row].most_common(1)[0]
        total = rows[row].total()
        if found and found[-1][2] == door:
            lo, _, _, r, t = found[-1]
            found[-1] = (lo, row, door, r + right, t + total)
        else:
            found.append((row, row, door, right, total))
    return found


def helped(used, request: dict, stands: dict[str, Stand], people: dict[str, list[dict]], ramps: dict[str, list[str]]) -> list[dict]:
    """Ai cần giúp, ngồi đâu, đi lối nào. people: {mã khu: danh sách từng ghế}, kể cả người chờ tại chỗ. ramps: lối không bậc của từng chỗ xe lăn."""
    rows = []
    for a in request["tier"]["areas"]:
        code, stand = a["code"], stands[a["code"]]
        part, labels = Part(code, None, a["x"], a["y"], a["turn"]), seat_labels(stand)
        door = {_key(p.cho): p.dich for p in used.nguoi if not p.than}
        free = iter(ramps.get(code, ()))
        for p in people[code]:
            if p["group"] not in ("assisted", "wheelchair"):
                continue
            if p["group"] == "wheelchair":
                ramp = next(free, None)
                out = f"{code}-{ramp}" if ramp and f"{code}-{ramp}" not in used.chan else None
            else:
                out = door.get(_key(part.at(stand.seats[p["seat"]])))
            rows.append({"area": code, "seat": labels[p["seat"]], "need": p["group"], "mate": labels[p["mate"]] if p["mate"] is not None else None,
                         "exit": out, "staff": out is None or p["mate"] is None})
    return sorted(rows, key=lambda r: (r["need"] != "wheelchair", not r["staff"], r["area"], r["seat"]))

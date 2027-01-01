"""Các bảng số của năm kịch bản trong docs, dựng từ database, và phép so tài liệu với database.

Trong docs mỗi bảng nằm giữa <!--SPRINT:tên--> và <!--/SPRINT-->. Bảng trong docs phải giống từng chữ với bảng dựng lại.
Ngoài bảng, mọi số có phần lẻ và mọi mã lõi nằm trong phần <!--SPRINT-LOI--> tới <!--/SPRINT-LOI--> phải tính ra được từ database.

Nhận: các lượt đã xong, bảng cửa ra, số so với người thật. Trả: {tên bảng: markdown}, và Item cho từng tài liệu."""
import re
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean

from .sprint_rules import STAY, Item, conclusion, held, stuck, vi
from results.tier_sheet import times_of

TITLES = {"KB-01": "Mở mọi lối", "KB-02": "Chặn lối 3 của khu A", "KB-03": "Có người dùng xe lăn", "KB-04": "Vật rơi ở khu A", "KB-05": "Cháy ở khu A"}
BLOCK = re.compile(r"<!--SPRINT:([a-z-]+)-->\n(.*?)\n<!--/SPRINT-->", re.S)
PROSE = re.compile(r"<!--SPRINT-LOI-->(.*?)<!--/SPRINT-LOI-->", re.S)
WHERE = {"kiem-chung.md": ("nguoi-that", "tong", "khu", "cua"), "nghiem-thu.md": ("cho-un", "ket-luan")}


def span(values, digits=0) -> str:
    low, high = vi(min(values), digits), vi(max(values), digits)
    return low if low == high else f"{low} đến {high}"


def table(head: str, rows: list[list]) -> str:
    names = head.split(" | ")
    return "\n".join([f"| {head} |", "|" + "---|" * len(names), *("| " + " | ".join(map(str, r)) + " |" for r in rows)])


def last_out(run: dict) -> float:
    """Giờ người cuối ra của cả khán đài. Khu VIP tính tới chân cầu thang."""
    areas = run["summary"]["areas"]
    return max([a["last_out"] for a in areas.values()]) if stuck(run) else run["summary"]["total_time"]


def at_stairs(run: dict, area: str) -> float:
    return run["summary"]["areas"][area]["last_out"]


def build(limits: dict, core: str, runs: dict[str, list[dict]], exits: dict[str, dict], people: list[dict]) -> dict[str, str]:
    """Chỉ dựng bảng nào đủ cả năm kịch bản, để tài liệu không nhận bảng thiếu dòng."""
    made = {}
    if all(len({r["seed"] for r in runs.get(c, [])}) >= limits["luot_toi_thieu"] for c in limits["kich_ban"]):
        made |= {"tong": total(runs, limits), "khu": by_area(runs), "cho-un": queues(runs), "ket-luan": verdicts(runs, limits)}
        if all(r["id"] in exits for rows in runs.values() for r in rows):
            made["cua"] = doors(runs, exits)
    if {r["case"] for r in people} >= set(limits["nguoi_that_giay"]):
        made["nguoi-that"] = against_people(people, limits)
    return made


def total(runs, limits) -> str:
    rows = []
    for code, mine in runs.items():
        clear, held_back = [r for r in mine if not stuck(r)], [held(r) for r in mine]
        t = [last_out(r) for r in clear]
        left = [stuck(r) for r in mine if stuck(r)]
        seen = [r["summary"].get("pairs") for r in mine]
        apart = f"{sum(p['apart'] for p in seen)} trên {vi(sum(p['count'] for p in seen), 0)}" if all(seen) else "không ghi"
        rows.append([code, TITLES[code], len(clear), *(vi(f(t)) if t else "không có" for f in (fmean, min, max)),
                     f"{sum(x > limits['moc_giay']['A'] for x in t)} trên {len(t)}", span(held_back) if any(held_back) else "không có sự cố",
                     f"{len(left)} ({sum(left)} người)" if left else 0, apart])
    return table("Kịch bản | Tình huống | Lượt tính giờ | Trung bình (giây) | Nhanh nhất | Chậm nhất | Lượt quá 480 giây | Còn lại vì sự cố (người) | Lượt có người kẹt | Cặp bị tách", rows)


def by_area(runs) -> str:
    def cell(times):
        return f"{vi(fmean(times))} ({vi(min(times))} đến {vi(max(times))})" if times else "không có"
    rows = []
    for code, mine in runs.items():
        clear = [r for r in mine if not stuck(r)]
        rows.append([code, *(cell([at_stairs(r, a) for r in clear]) for a in ("A", "B", "VIP")), cell([times_of(r["summary"])["VIP"] for r in clear])])
    return table("Kịch bản | Khu A | Khu B | Khu VIP, tới chân cầu thang | Khu VIP, ước tính tới hành lang ngoài", rows)


def queues(runs) -> str:
    """Hai lối bậc có hàng chờ lâu nhất của mỗi kịch bản, trung bình các lượt không có người kẹt."""
    rows = []
    for code, mine in runs.items():
        seen = defaultdict(list)
        for r in mine:
            for area, spots in r["summary"]["hotspots"].items() if not stuck(r) else ():
                for h in spots:
                    if h["place"].startswith("loi-"):
                        seen[area, h["place"][4:]].append(h)
        worst = sorted(seen.items(), key=lambda kv: -sum(h["lasting"] for h in kv[1]))[:2]
        rows += [[code, TITLES[code], f"Khu {a}, lối bậc {n}", f"{vi(fmean(h['lasting'] for h in hs), 0)} giây", vi(fmean(h["queue"] for h in hs), 0)]
                 for (a, n), hs in worst]
    return table("Kịch bản | Tình huống | Lối bậc | Hàng chờ liên tục | Đông nhất, người", rows)


def verdicts(runs, limits) -> str:
    rows = []
    for code, mine in runs.items():
        said, each = conclusion(mine, limits)
        clear = [last_out(r) for r in mine if not stuck(r)]

        def over(areas):
            late = [sum(t > each[a]["limit"] for t in each[a]["times"]) for a in areas]
            return "; ".join(f"khu {a} {n} trên {len(each[a]['times'])}" for a, n in zip(areas, late))
        left = sum(stuck(r) for r in mine)
        rows.append([code, TITLES[code], vi(mine[0]["people"], 0), f"{span(clear, 1)} giây" if clear else "không có", over(("A", "B")), over(("VIP",)),
                     f"{left} người, {sum(stuck(r) > 0 for r in mine)} lượt" if left else "0", f"**{said[0].upper()}{said[1:]}**"])
    return table("Kịch bản | Tình huống | Người | Người cuối ra | Lượt quá mốc 480 giây | Lượt quá mốc 360 giây, ước tính | Người kẹt | Kết luận", rows)


def doors(runs, exits) -> str:
    """Khu nào đi cửa nào, số người trung bình mỗi lượt. Cộng ngang bằng số khán giả của khu."""
    names = sorted({d for rows in runs.values() for r in rows for c in exits[r["id"]].values() for d in c} - {STAY}, key=lambda d: (not d.startswith("A"), d.startswith("VIP"), d))
    rows = []
    for code, mine in runs.items():
        sums = defaultdict(Counter)
        for r in mine:
            for block, c in exits[r["id"]].items():
                sums[block.split("-")[0]].update(c)
        for area in sorted(sums):
            c = sums[area]
            rows.append([code, area, vi(sum(c.values()) / len(mine), 0), *(vi(c[d] / len(mine)) if c[d] else "0" for d in [*names, STAY])])
    return table(" | ".join(["Kịch bản", "Khu ngồi", "Khán giả", *(f"Cửa {d}" for d in names), "Chưa ra"]), rows)


def against_people(people, limits) -> str:
    rows = []
    for case, measured in limits["nguoi_that_giay"].items():
        t = [r["time"] for r in people if r["case"] == case]
        off = [fmean(t) / m - 1 for m in measured]
        rows.append([f"Thí nghiệm {case}", " và ".join(map(str, measured)), vi(fmean(t)), f"{vi(min(t))} đến {vi(max(t))}", len(t),
                     ", ".join(f"{'chậm' if o > 0 else 'nhanh'} hơn {vi(100 * abs(o))}%" for o in off),
                     "Đạt" if max(map(abs, off)) <= limits["lech_nguoi_that"] else "Không đạt"])
    return table("Kịch bản | Đo thực tế (giây) | Mô hình, trung bình (giây) | Nhanh nhất đến chậm nhất | Số lượt | Mô hình so với thực tế | Trong 10%", rows)


def write(docs: list[Path], made: dict[str, str]) -> None:
    for d in docs:
        text = d.read_text(encoding="utf-8")
        d.write_text(BLOCK.sub(lambda m: f"<!--SPRINT:{m[1]}-->\n{made.get(m[1], m[2])}\n<!--/SPRINT-->", text), encoding="utf-8", newline="\n")


def check(docs: dict[str, str], made: dict[str, str], core: str, limits: dict) -> list[Item]:
    items = []
    for name, wanted in WHERE.items():
        text = docs.get(name, "")
        have = dict(BLOCK.findall(text))
        title = f"Số trong {name} khớp database"
        if missing := [w for w in wanted if w not in made]:
            items.append(Item(title, None, f"chưa đủ số để dựng bảng {', '.join(missing)}", "Code"))
            continue
        wrong = [f"bảng {w} " + ("không có trong tài liệu" if w not in have else f"lệch ở {_first(have[w], made[w])}") for w in wanted if have.get(w) != made[w]]
        prose = " ".join(PROSE.findall(text))
        known = set(re.findall(r"\d+,\d+", " ".join(made.values())))
        if odd := sorted(set(re.findall(r"\d+,\d+", BLOCK.sub("", prose))) - known):
            wrong.append(f"số trong câu chữ không có trong bảng: {', '.join(odd[:5])}")
        if other := sorted(set(re.findall(r"`([0-9a-f]{12})`", prose)) - {core}):
            wrong.append(f"còn ghi lõi {', '.join(other)}")
        if f"`{core}`" not in prose:
            wrong.append(f"chưa ghi lõi {core}")
        if gone := [k for k in limits["ngoai_pham_vi"] if not re.search(rf"{k}[^\n]*ngoài phạm vi", text)]:
            wrong.append(f"chưa ghi {', '.join(gone)} là ngoài phạm vi")
        items.append(Item(title, not wrong, "; ".join(wrong) or f"{len(wanted)} bảng giống hệt bảng dựng từ database", "Tài liệu"))
    return items


def _first(old: str, new: str) -> str:
    for n, (a, b) in enumerate(zip(old.splitlines(), new.splitlines()), 1):
        if a != b:
            ours, theirs = a.split(" | "), b.split(" | ")
            return next((f"dòng {n}: ghi {x.strip('| ')}, database {y.strip('| ')}" for x, y in zip(ours, theirs) if x != y), f"dòng {n}")
    return "số dòng"

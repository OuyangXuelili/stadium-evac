"""Luật của từng mục trong bộ kiểm Sprint 2 và 3. Chỉ tính trên dữ liệu đưa vào, không đọc database, không gọi mạng.

Nhận: các lượt đã xong, số so với người thật, log agent, kết quả bài thử. Trả: Item(tên mục, đạt hay không, số đo, phiên cần sửa).
ok là None khi chưa có số để xét; bộ kiểm coi như chưa đạt."""
import hashlib
import re
from collections import Counter, defaultdict
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from statistics import fmean
from typing import NamedTuple

from results.acceptance import conclude
from results.tier_sheet import judge, times_of

STAY = "chưa ra"

# Các mục lấy từ tiêu chí hoàn thành trong bảng giao việc. Mục không có ở đây là nhóm tự đặt thêm, vẫn chấm và vẫn tính vào tổng
GIVEN = re.compile(r"KB-\d+: (đủ \d+ lượt|có kết luận|bảng khu nào đi cửa nào)|So với người thật, lệch|Tắt API|Agent đúng")


class Item(NamedTuple):
    name: str
    ok: bool | None
    found: str
    who: str
    waiting: bool = False  # đạt nhờ cách tính chưa được xác nhận, theo yêu cầu gốc thì không đạt


def vi(x: float, digits: int = 1) -> str:
    """Số viết kiểu Việt Nam, 1.234,5. Nửa thì làm tròn lên, 193,25 thành 193,3, như các tài liệu đã công bố."""
    x = Decimal(x).quantize(Decimal(1).scaleb(-digits), ROUND_HALF_UP)
    return f"{x:,f}".translate(str.maketrans(",.", ".,"))


def by_block(zones: dict[str, dict]) -> dict[str, dict]:
    """zones chia nhỏ tới nửa khối và hàng; gộp lại thành khối ghế như bảng kết luận."""
    found = defaultdict(Counter)
    for zone, exits in zones.items():
        found["-".join(zone.split("-")[:2])].update(exits)
    return {k: dict(v) for k, v in found.items()}


def held(run: dict) -> int:
    """Người ở đúng chỗ sự cố, hết đường ra, hoặc không tự đi được vì khí độc."""
    seen = run["summary"].get("incident") or {}
    return seen.get("hit", 0) + seen.get("cut_off", 0) + (seen.get("exposure") or {}).get("down", 0)


def stuck(run: dict) -> int:
    """Kẹt do mô hình: chưa ra mà không phải vì sự cố."""
    return run["remaining"] - held(run)


def scenario(code: str, runs: list[dict], core: str, exits: dict[str, dict], limits: dict) -> list[Item]:
    mine = [r for r in runs if r["core"] == core]
    return [enough(code, runs, mine, limits), nobody_left(code, mine, limits), pairs(code, mine, limits), verdict(code, mine, limits),
            doors(code, mine, exits, limits)]


def enough(code, runs, mine, limits) -> Item:
    seeds, need = {r["seed"] for r in mine}, limits["luot_toi_thieu"]
    other = Counter(r["core"] for r in runs if r not in mine)
    same = len(mine) - len({(r["summary"]["total_time"], str(r["summary"]["areas"])) for r in mine})
    found = f"{len(seeds)} seed khác nhau trên {need}" + (f", {same} lượt ra y hệt lượt khác" if same else "")
    if other and len(seeds) < need:
        found += ", lượt của lõi khác không tính: " + ", ".join(f"{c} có {n}" for c, n in other.items())
    return Item(f"{code}: đủ {need} lượt cùng lõi", len(seeds) >= need and not same, found, "Code")


def nobody_left(code, mine, limits) -> Item:
    name = f"{code}: không ai kẹt, trừ người không ra được vì cháy"
    if not mine:
        return Item(name, None, "chưa có lượt", "Code")
    wrong, left, excused, waiting, blocked = [], [], [], [], []
    for r in mine:
        s, seen = r["summary"], r["summary"].get("incident") or {}
        by_area = sum(a["remaining"] for a in s["areas"].values())
        if r["remaining"] != s["remaining"] or by_area != r["remaining"] or s["people"] - r["remaining"] != sum(s["exits"].values()):
            wrong.append(r["seed"])
        if stuck(r):
            left.append((r["seed"], stuck(r)))
        if held(r):
            kind = seen.get("kind")
            (excused if kind in limits["su_co_duoc_tru"] else waiting if kind in limits["su_co_tru_cho_xac_nhan"] else blocked).append(held(r))
    found = [f"seed {seed} kẹt {n} người" for seed, n in left] or ["không ai kẹt do mô hình"]
    if excused:
        found.append(f"{min(excused)} đến {max(excused)} người mỗi lượt không ra được vì cháy, được trừ")
    if waiting:
        found.append(f"{min(waiting)} đến {max(waiting)} người mỗi lượt ở đúng chỗ vật rơi, tạm trừ và chờ xác nhận; theo yêu cầu gốc chỉ trừ cháy thì mục này không đạt")
    if blocked:
        found.append(f"{min(blocked)} đến {max(blocked)} người mỗi lượt còn ở chỗ sự cố không phải cháy, không được trừ")
    if wrong:
        found.append(f"số người ra và còn lại không khớp nhau ở seed {wrong}")
    most = max((n for _, n in left), default=0)
    ok = most <= limits["nguoi_ket_toi_da"] and not blocked and not wrong
    return Item(name, ok, "; ".join(found), "Code", ok and bool(waiting))


def pairs(code, mine, limits) -> Item:
    top = limits["cap_tach_toi_da"]
    name = f"{code}: cặp đi cùng bị tách không quá {top:.0%}"
    have = [r["summary"]["pairs"] for r in mine if r["summary"].get("pairs")]
    if not mine or len(have) < len(mine):
        return Item(name, None, f"{len(have)} trên {len(mine)} lượt có ghi số cặp tách", "Code")
    apart, count = sum(p["apart"] for p in have), sum(p["count"] for p in have)
    return Item(name, count > 0 and apart <= top * count, f"{apart} trên {vi(count, 0)} cặp, {vi(100 * apart / max(count, 1), 2)}%", "Code")


def conclusion(mine: list[dict], limits: dict) -> tuple[str, dict]:
    """(đạt, không đạt hoặc chưa kết luận; {khu: kết luận của khu}). Tính theo mốc trong sprint_limits.json, không theo mốc ghi trong lượt."""
    each = {}
    for area, limit in limits["moc_giay"].items():
        here = [r for r in mine if r["summary"]["areas"].get(area, {}).get("people")]
        clear = [times_of(r["summary"])[area] for r in here if not stuck(r)]
        if here:
            each[area] = conclude(clear, len(here), len(here) - len(clear), limit) | {"times": clear}
    states = {v["state"] for v in each.values()}
    if states & {"stuck", "over"} or any(r["remaining"] for r in mine):  # nghiệm thu đòi mọi người ra hết, nên còn người vì sự cố cũng là không đạt
        return "không đạt", each
    return ("chưa kết luận" if not each or states & {"few", "unsure", "failed", "running"} else "đạt"), each


def verdict(code, mine, limits) -> Item:
    name = f"{code}: có kết luận so với mốc 480 giây, khu VIP 360 giây"
    if not mine:
        return Item(name, None, "chưa có lượt", "Code")
    said, each = conclusion(mine, limits)
    web = judge({a: a for a in mine[0]["summary"]["areas"]}, [{"status": "done", "summary": r["summary"]} for r in mine], {})["state"]
    shown = {"ok": "đạt", "noted": "đạt", "stuck": "không đạt", "over": "không đạt"}.get(web, "chưa kết luận")
    limits_in_run = {a: v.get("limit") for a, v in mine[0]["summary"]["areas"].items()}
    found = f"{said}. Lượt quá mốc: " + ", ".join(
        f"khu {a} {sum(t > v['limit'] for t in v['times'])} trên {len(v['times'])}" for a, v in each.items())
    if shown != said:
        found += f"; web lại ghi {shown}"
    if limits_in_run != limits["moc_giay"]:
        found += f"; mốc trong lượt chạy là {limits_in_run}"
    return Item(name, said != "chưa kết luận" and shown == said and limits_in_run == limits["moc_giay"], found, "Code")


def doors(code, mine, exits, limits) -> Item:
    name = f"{code}: bảng khu nào đi cửa nào khớp số khán giả"
    have = [r for r in mine if r["id"] in exits]
    if not mine or len(have) < len(mine):
        return Item(name, None, f"{len(have)} trên {len(mine)} lượt có bảng", "Code")
    wrong, worst = [], 0.0
    for r in have:
        table, people = exits[r["id"]], r["summary"]["people"]
        total = Counter()
        for c in table.values():
            total.update(c)
        by_area = Counter()
        for block, c in table.items():
            by_area[block.split("-")[0]] += sum(c.values())
        if sum(total.values()) != people or people != r["people"] or total[STAY] != r["remaining"]:
            wrong.append(f"seed {r['seed']}: bảng {sum(total.values())}, khán giả {r['people']}, chưa ra {total[STAY]} so với {r['remaining']}")
        elif any(by_area[a] != v["people"] for a, v in r["summary"]["areas"].items()):
            wrong.append(f"seed {r['seed']}: số người từng khu lệch")
        names = (set(total) | set(r["summary"]["exits"])) - {STAY}
        worst = max(worst, sum(abs(total[d] - r["summary"]["exits"].get(d, 0)) for d in names) / 2 / people)
    found = "; ".join(wrong[:3]) or f"{len(have)} lượt, mỗi lượt đủ {vi(have[0]['people'], 0)} người, so với số đếm ở cửa lệch nhiều nhất {vi(100 * worst, 2)}%"
    return Item(name, not wrong and worst <= limits["lech_dem_cua"], found, "Code")


def real_people(rows: list[dict], limits: dict) -> Item:
    top, need = limits["lech_nguoi_that"], limits["luot_toi_thieu"]
    name = f"So với người thật, lệch tối đa {top:.0%}"
    found, ok = [], True
    for case, measured in limits["nguoi_that_giay"].items():
        mine = {r["seed"]: r for r in rows if r["case"] == case}
        if len(mine) < need:
            return Item(name, None, f"thí nghiệm {case} mới có {len(mine)} lượt bằng lõi này", "Code")
        off = [fmean(r["time"] for r in mine.values()) / m - 1 for m in measured]
        left = sum(r["left"] for r in mine.values())
        ok &= max(map(abs, off)) <= top and not left
        found.append(f"thí nghiệm {case} " + " và ".join(f"{'+' if o > 0 else ''}{vi(100 * o)}%" for o in off) + (f", còn {left} người" if left else ""))
    return Item(name, ok, "; ".join(found), "Code")


def doors_people(rows: list[dict], text: str, core: str, limits: dict) -> Item:
    """Bốn ca người thật mở và đóng cánh cửa. Xét cả số từng lượt và bảng đã công bố của đúng lõi này trong tài liệu:
    hai bộ chạy trên hai máy, ra hơi khác nhau, nên có bộ nào không đạt là không đạt, không chọn bộ đẹp hơn."""
    top, need = limits["lech_nguoi_that"], limits["luot_toi_thieu"]
    name, found, ok = f"So với người thật, ca mở và đóng cánh cửa, lệch tối đa {top:.0%}", [], True
    head = re.search(rf"đóng một cánh cửa, lõi `{core}`.*?(?=\n\n[^|])", text, re.S)
    for case, measured in limits["nguoi_that_dong_cua_giay"].items():
        seen, mine = [], {r["seed"]: r for r in rows if r["case"] == case}
        clear = [r["time"] for r in mine.values() if not r["left"]]
        if len(mine) >= need and clear:
            seen.append(("từng lượt", fmean(clear), sum(r["left"] for r in mine.values())))
        if head and (row := re.search(rf"^\|[^|\n]*\({case}\)[^|\n]*\|[^|\n]*\|[^|\n]*\| *([\d.,]+) *\|.*$", head[0], re.M)):
            left = re.search(r"còn (\d+) người kẹt", row[0])
            seen.append(("bảng đã công bố", float(row[1].replace(".", "").replace(",", ".")), int(left[1]) if left else 0))
        if not seen:
            return Item(name, None, f"chưa có số ca {case} bằng lõi này", "Code")
        ok &= all(abs(time / measured - 1) <= top and not left for _, time, left in seen)
        found.append(f"{case} " + ", ".join(f"{vi(100 * (time / measured - 1))}% ({where}{f', còn {left} người kẹt' if left else ''})" for where, time, left in seen))
    return Item(name, ok, "; ".join(found), "Code")


def read_log(text: str, count: int) -> dict:
    """Đọc lại từng câu, không tin dòng tổng kết: câu ghi đúng mà câu trả lời không chứa đáp án số thì tính là sai.
    Câu ghép sẵn là khi mô hình lỗi, phần mềm tự trả lời từ database; người hỏi vẫn nhận số đúng nên tính là đúng, và ghi rõ có mấy câu."""
    asked = re.findall(r"^(\d+)\. \[([^\]]+)\] (.*?)\n(.*?)^\s*đáp án: (.*?)$", text, re.M | re.S)
    wrong = []
    for n, mark, _, answer, expected in asked:
        said = {float(x.replace(".", "").replace(",", ".")) for x in re.findall(r"\d+(?:\.\d{3})*(?:,\d+)?", answer)}
        numbers = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", expected)] if re.fullmatch(r"[\d.,() ]+", expected.strip()) else []
        reversed_ = expected.strip() == "đạt" and "không đạt" in answer.lower()
        if not mark.startswith("đúng") or any(x not in said for x in numbers) or reversed_:
            wrong.append(int(n))
    total = re.search(r"Đúng (\d+) trên (\d+) câu", text)
    whole = [int(a[0]) for a in asked] == list(range(1, count + 1))
    return {"asked": len(asked), "wrong": wrong, "whole": whole, "canned": sum(mark == "đúng, câu ghép sẵn" for _, mark, *_ in asked),
            "good": whole and not wrong and bool(total) and total.groups() == (str(count),) * 2 and not re.search(r"\bfailed\b", text)}


def agent(logs: list[tuple[str, str]], hashes: dict[str, str], home: Path, limits: dict) -> Item:
    """logs: cũ trước mới sau. hashes: {tên log: mã sha256 của code lúc chạy log đó}. Lần chưa hỏi được câu nào thì không tính là một lần; lần hỏi dở dang thì cắt chuỗi."""
    need, count = limits["lan_dung_lien_tiep"], limits["cau_hoi_agent"]
    name = f"Agent đúng {count} câu {need} lần liền"
    read = [(n, read_log(t, count)) for n, t in logs]
    last = [(n, r) for n, r in read if r["asked"]][-need:]
    if len(last) < need:
        return Item(name, None, f"mới có {len(last)} log hỏi được câu", "Code1")
    found = "; ".join(f"{n}: " + (f"đúng {count}" + (f", trong đó {r['canned']} câu ghép sẵn" if r["canned"] else "") if r["good"] else f"sai câu {r['wrong']}" if r["wrong"] else f"mới hỏi {r['asked']} câu, chưa xong")
                      for n, r in last)
    listed = {n: re.findall(r"^([0-9a-f]{64}) [ *](\S+)$", hashes.get(n, ""), re.M) for n, _ in last}
    changed = sorted({p for rows in listed.values() for h, p in rows if h not in _hashes(home / p)})
    if missing := [n for n, rows in listed.items() if not rows]:
        found += f"; chưa có mã code của {', '.join(missing)}"
    elif changed:
        found += f"; code đang kiểm khác code lúc hỏi: {', '.join(changed)}"
    return Item(name, all(r["good"] for _, r in last) and not missing and not changed, found, "Code1")


def _hashes(file: Path) -> set[str]:
    """Git trên Windows có thể đổi cách xuống dòng, nên nhận cả hai kiểu."""
    if not file.exists():
        return set()
    unix = file.read_bytes().replace(b"\r\n", b"\n")
    return {hashlib.sha256(x).hexdigest() for x in (unix, unix.replace(b"\n", b"\r\n"))}


def code(found: dict | None) -> list[Item]:
    names = ("Bài thử đạt", "Lint và build web đạt")
    if not found:
        return [Item(n, None, "chưa chạy cho đúng code này", "Code") for n in names]
    if jobs := found.get("jobs"):
        groups = [{k: v for k, v in jobs.items() if k.startswith(p)} for p in ("backend", "frontend")]
        return [Item(n, bool(g) and set(g.values()) == {"success"}, found["where"] + ": " + ", ".join(f"{k} {v}" for k, v in g.items()), "Code")
                for n, g in zip(names, groups)]
    t = found["pytest"]
    bad = t["failures"] + t["errors"]
    return [Item(names[0], not bad and t["tests"] > t["skipped"], f"{found['where']}: {t['tests'] - bad - t['skipped']} đạt, {bad} lỗi, {t['skipped']} bỏ qua", "Code"),
            Item(names[1], found["lint"] == found["build"] == 0, f"{found['where']}: lint mã thoát {found['lint']}, build mã thoát {found['build']}", "Code")]

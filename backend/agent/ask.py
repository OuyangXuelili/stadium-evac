"""Các hàm để agent tra số liệu và soạn kịch bản nháp. Không hàm nào ghi vào database.
Phần nói thành lời nằm ở talk.py. Các hàm whole_ là cả khán đài, ba khu chạy chung, nơi có năm kịch bản KB-01 đến KB-05.

Agent chỉ được nói số có trong kết quả trả về ở đây. Không có số thì hàm trả about = "chưa có" kèm lý do, agent nói lại đúng
như vậy, không tự ước lượng. Hàm nào cũng đi qua Workflow nên theo đúng quyền và đúng khu của người đang hỏi.

Nhận: câu hỏi đã tách thành tham số. Trả: số liệu có nguồn, hoặc lý do chưa có."""
import re
from collections import Counter
from functools import wraps

from fastapi import HTTPException

from audience import headcount as counting
from scenarios.situation import accounted
from workflow import Workflow

MODES = {"nearest": "khán giả tự đi", "plan": "theo phiếu", "led": "LED đổi hướng"}
WAYS = MODES | {"first": "khu cháy ra trước, khu khác chờ thêm"}
PEOPLE = {"adult": "người lớn", "young": "người trẻ", "older": "người già", "child": "trẻ em",
          "assisted": "người cần đi kèm", "wheelchair": "người dùng xe lăn"}
STATES = {"running": "đang chạy", "stuck": "không đạt, có lượt có người không ra được", "failed": "chưa đủ kết quả, có lượt lỗi hoặc đã hủy",
          "over": "không đạt, có lượt vượt mốc", "few": "chưa kết luận, chưa đủ số lượt", "unsure": "chưa kết luận, cần chạy thêm",
          "noted": "đạt, có việc cần xem lại", "ok": "đạt", "done": "đã chạy, không có mốc để so"}


class Missing(Exception):
    """Không có số để trả lời, kèm lý do."""


def missing(why: str) -> dict:
    return {"about": "chưa có", "why": why}


def said(tool):
    """Hàm không tìm được số thì trả lý do, không báo lỗi."""
    @wraps(tool)
    def safe(*args, **kwargs):
        try:
            return tool(*args, **kwargs)
        except Missing as e:
            return missing(str(e))
    return safe


def seconds(spread: dict | None) -> dict | None:
    return spread and {k: round(v, 1) for k, v in spread.items()}


def named(items: list[dict], name: str, read=str) -> dict:
    """Kịch bản theo mã, đúng tên, hoặc số hiệu như KB-02 khi chỉ có một. Không đoán tên gần giống, để không trả số của kịch bản khác."""
    name = name.strip()
    exact = [s for s in items if name in (s["id"], s["name"], read(s["name"]))]
    found = exact or [s for s in items if re.fullmatch(r"KB-\d\d", name, re.I) and s["name"].lower().startswith(f"{name.lower()},")]
    if not found:
        raise Missing(f"Không có kịch bản tên “{name}”")
    if len(names := list(dict.fromkeys(read(s["name"]) for s in found))) > 1:
        raise Missing(f"Có nhiều kịch bản “{name}”, phải nói rõ tên: {'; '.join(f'“{n}”' for n in names[:8])}")
    return found[0]


CODE = re.compile(r"\bKB[-\s]?0*(\d{1,3})\b", re.I)


def number(scenario: dict) -> int | None:
    found = CODE.match(scenario["name"])
    return int(found[1]) if found else None


def codes(w: Workflow, text: str) -> tuple[list[str], list[str]]:
    """Các số hiệu như KB-07 có trong câu nói: (số hiệu không có kịch bản nào, số hiệu đang có). Tìm cả ở khu đang xem lẫn cả khán đài."""
    asked = dict.fromkeys(int(n) for n in CODE.findall(text))
    if not asked:
        return [], []
    have = {number(s) for s in [*w.scenarios(), *whole_options(w)]}
    return [f"KB-{n:02}" for n in asked if n not in have], [f"KB-{n:02}" for n in asked if n in have]


def only_whole(w: Workflow, scenario: str) -> bool:
    """Số hiệu này chỉ có ở cả khán đài, khu đang xem không có. Để hàm của một khu không báo nhầm là không có kịch bản."""
    asked = CODE.match(scenario.strip())
    return bool(asked) and int(asked[1]) not in {number(s) for s in w.scenarios()} and int(asked[1]) in {number(s) for s in whole_options(w)}


def unknown_codes(w: Workflow, text: str) -> list[str]:
    return codes(w, text)[0]


def pick(w: Workflow, name: str) -> dict:
    return named(w.scenarios(), name)


def options(w: Workflow, scenario_id: str) -> dict:
    """Lần chạy mới nhất của từng cách đi, không gồm các lần có đặt thứ tự ra trước."""
    found = {}
    for o in w.options(scenario_id):  # mới nhất trước
        if not o["request"].get("priority"):
            found.setdefault(o["request"]["mode"], o)
    return found


def stand(w: Workflow) -> dict:
    """Chỉ một khu đang xem: số ghế, lối ra, mốc thời gian, nguồn và các điểm chưa chắc. Người dùng gọi tên khu, như Khu A, Khu B, Khu VIP,
    thì dùng whole_stand vì hàm này không biết các khu khác.
    limit_seconds: mọi người trong khu phải ra hết trong bao nhiêu giây."""
    p = w.product()
    facts = p["facts"]
    return {"about": p["stand"].name, "seats": len(p["layout"]["seats"]), "design_seats": facts.get("design_seats"),
            "rows": p["rows"], "blocks": p["blocks"], "exits": list(p["layout"]["exits"]), "limit_seconds": facts.get("limit"),
            "limit_source": facts.get("limit_source"), "source": facts.get("source"), "unsure": facts.get("notes", [])}


def scenarios(w: Workflow) -> dict:
    """Danh sách kịch bản và kết luận hiện có của từng cách đi."""
    items = [{"name": s["name"], "people": s["people"], "blocked_exits": s["blocked"], "fallen_debris": bool(s["incident"]), "old_layout": s["stale"],
              "results": {MODES[m]: STATES[r["verdict"]["state"]] for m, r in s["results"].items() if m in MODES}} for s in w.scenarios()]
    return {"about": f"{len(items)} kịch bản", "scenarios": items} if items else missing("Khu này chưa có kịch bản nào")


@said
def result(w: Workflow, scenario: str, mode: str = "nearest") -> dict:
    """Kết quả của một kịch bản với một cách đi: nearest, plan hoặc led."""
    found = pick(w, scenario)
    option = options(w, found["id"]).get(mode)
    if not option:
        return missing(f"Kịch bản này chưa chạy cách {MODES.get(mode, mode)}")
    stats, verdict = option["stats"], option["verdict"]
    if not stats:
        return missing(f"Chưa có lượt nào xong. Tình trạng: {STATES[verdict['state']]}")
    warn = [*(["Mặt bằng đã đổi, kết quả chỉ để đối chiếu"] if option["stale"] else []),
            *(["Chạy bằng lõi mô phỏng cũ, cần chạy lại trước khi dùng"] if option["old_core"] else []),
            *([f"Mới có {stats['count']} lượt ra hết, cần ít nhất {verdict['needed']} lượt mới kết luận được"] if stats["count"] < verdict["needed"] else []),
            *([f"{stats['stuck']} lượt có người không ra được, không tính vào trung bình"] if stats["stuck"] else []), *verdict["notes"]]
    return {"about": f"{found['name']}, {MODES[mode]}", "people": option["people"], "verdict": STATES[verdict["state"]],
            "limit_seconds": verdict["limit"], "runs_everyone_out": stats["count"], "runs_with_people_left": stats["stuck"],
            "total_seconds": seconds(stats["total_time"]), "acceptance_seconds": verdict["fit"] and round(verdict["fit"]["bound"], 1),
            "groups": {PEOPLE[g]: {"people": v["people"], "last_out_seconds": seconds(v["total_time"])} for g, v in stats["groups"].items()},
            "warnings": warn, "evidence": {"option": option["id"], "seeds": [r["seed"] for r in option["runs"] if r["status"] == "done"],
                                           "engine": next((r["engine_version"] for r in option["runs"]), None)}}


@said
def compare(w: Workflow, scenario: str, first: str = "nearest", second: str = "plan") -> dict:
    """So hai cách đi bằng các lượt cùng seed. Chỉ nói nhanh hơn khi mọi cặp lượt đều nhanh hơn và có từ 10 cặp.
    faster_by_seconds: cách nhanh hơn ra hết sớm hơn cách kia bao nhiêu giây, chỉ có khi đã kết luận được."""
    found = pick(w, scenario)
    return race(found["name"], options(w, found["id"]), first, second,
                lambda o: {r["seed"]: r["summary"]["total_time"] for r in o["runs"] if r["status"] == "done" and not r["remaining"]})


def race(name: str, have: dict, first: str, second: str, times_of) -> dict:
    """have: {cách đi: phương án}. times_of: phương án thành {seed: giây}, chỉ các lượt mọi người đều ra."""
    if lack := [WAYS.get(m, m) for m in (first, second) if m not in have]:
        return missing(f"Kịch bản này chưa chạy cách {' và '.join(lack)}")
    cores = {r["engine_version"] for m in (first, second) for r in have[m]["runs"]}
    if len(cores) > 1:
        return missing("Hai cách đi chạy bằng hai bản lõi khác nhau nên không so được, cần chạy lại")
    times = [times_of(have[m]) for m in (first, second)]
    gaps = [times[0][s] - times[1][s] for s in sorted(times[0].keys() & times[1].keys())]
    if not gaps:
        return missing("Chưa có cặp lượt cùng seed nào đều ra hết")
    needed = have[first]["verdict"]["needed"]
    faster = second if all(g > 0 for g in gaps) else first if all(g < 0 for g in gaps) else None
    size = sorted(abs(g) for g in gaps)
    sure = faster and len(gaps) >= needed
    return {"about": f"{name}: {WAYS[first]} so với {WAYS[second]}", "pairs": len(gaps),
            "conclusion": f"chưa kết luận, mới có {len(gaps)} cặp lượt, cần {needed}" if len(gaps) < needed
            else f"{WAYS[faster]} nhanh hơn ở mọi cặp lượt" if faster else "chưa kết luận, có cặp nhanh hơn, có cặp chậm hơn",
            "seconds_saved_by_second": {"mean": round(sum(gaps) / len(gaps), 1), "min": round(min(gaps), 1), "max": round(max(gaps), 1)},
            # số dương, không phụ thuộc người hỏi đặt cách nào trước
            **({"faster_by_seconds": {"mean": round(sum(size) / len(size), 1), "min": round(size[0], 1), "max": round(size[-1], 1)}} if sure else {}),
            "evidence": {WAYS[m]: have[m]["id"] for m in (first, second)}}


@said
def crowding(w: Workflow, scenario: str, mode: str = "nearest", top: int = 5) -> dict:
    """Các chỗ phải chờ lâu nhất. Thời gian chờ là tổng của mọi người ở chỗ đó, trung bình một lượt."""
    found = pick(w, scenario)
    option = options(w, found["id"]).get(mode)
    spots = option and option["stats"] and option["stats"]["hotspots"]
    if not spots:
        return missing("Chưa có kết quả chỗ ùn cho kịch bản và cách đi này")
    return {"about": f"{found['name']}, {MODES[mode]}", "places": [
        {"place": h["label"], "wait_seconds_all_people": round(h["wait"], 1), "longest_queue_people": h["queue"], "dead_spot": h["dead"]}
        for h in sorted(spots, key=lambda h: -h["wait"])[:max(1, min(top, 20))]], "evidence": {"option": option["id"]}}


def no_head(w: Workflow, name: str) -> dict:
    """Không có tên đó thì kể các tên đang có, để người hỏi hay mô hình khỏi phải đoán."""
    have = "; ".join(f"“{h['name']}”" for h in w.headcounts()[:8])
    return missing(f"Không có lần chốt khán giả tên “{name}”. " + (f"Các lần chốt đang có, mới nhất trước: {have}" if have else "Chưa chốt khán giả lần nào"))


def head(w: Workflow, name: str) -> dict | None:
    return next((h for h in w.headcounts() if name in (h["id"], h["name"])), None)


def audience(w: Workflow, name: str | None = None) -> dict:
    """Số khán giả đã chốt theo nhóm, số vé đã bán, số đã vào cổng. Không nêu tên thì lấy lần chốt mới nhất, about là tên của lần chốt đó."""
    found = head(w, name) if name else next(iter(w.headcounts()), None)
    if not found:
        return no_head(w, name) if name else missing("Chưa chốt khán giả lần nào")
    if found["total"] is None:
        return missing("Vé và camera lệch nhau, kỹ sư chưa chọn số để chốt")
    return {"about": found["name"], "people": found["total"], "simulated": found["simulated"], "sold": found["sold"], "scanned": found["scanned"],
            "camera": found["camera"], "groups": {PEOPLE[g]: n for g, n in found["groups"].items()}, "old_layout": found["stale"],
            "warnings": found["notes"], "evidence": {"headcount": found["id"]}}


def audience_at(w: Workflow, name: str, at: str) -> dict:
    """Ai đang ở đâu lúc xảy ra sự cố, theo file sự kiện. at: giờ:phút, ví dụ 19:45."""
    found = head(w, name)
    if not found:
        return no_head(w, name)
    if not found["events"]:
        return missing("Lần chốt này không có file sự kiện nên không biết ai ở ghế theo giờ")
    if not counting.CLOCK.fullmatch(at):
        return missing(f"“{at}” không phải giờ:phút")
    when = counting.minute(at)
    first, last = found["events"]
    rows, where, groups = w.count_at(found["id"], when)["rows"], Counter(), Counter()
    for r in rows:
        where[r["status"]] += r["people"]
        if r["status"] == "in_seat":
            groups[PEOPLE[r["person_group"]]] += r["people"]
    return {"about": f"{found['name']} lúc {at}", "in_seat": where["in_seat"], "left_seat": where["left_seat"], "inside_not_seated": where["entered"],
            "not_arrived": where["not_entered"], "in_seat_groups": dict(groups), "evidence": {"headcount": found["id"]},
            "warnings": [] if first <= when <= last else [f"Ngoài khoảng có dữ liệu, từ {counting.clock(first)} đến {counting.clock(last)}"]}


@said
def exits(w: Workflow, scenario: str) -> dict:
    """Phiếu đề xuất của kịch bản đưa bao nhiêu người ra mỗi lối. Đây là đề xuất, chưa phải kết quả mô phỏng."""
    found = pick(w, scenario)
    rows = w.guests(found["id"])
    return {"about": f"{found['name']}, phiếu đề xuất", "people": sum(not r["staff_escort"] for r in rows),
            "by_exit": dict(sorted(Counter(r["suggested_exit"] for r in rows if not r["staff_escort"]).items())),
            "need_staff": sum(bool(r["staff_escort"]) for r in rows), "blocked_exits": found["blocked"], "evidence": {"scenario": found["id"]}}


def draft(w: Workflow, name: str, audience: str, blocked: list[str]) -> dict:
    """Soạn kịch bản nháp. Không lưu, không chạy: người dùng xem rồi tự bấm tạo."""
    found, product = head(w, audience), w.product()
    layout, place = product["layout"], (product["facts"].get("place") or {}).get("code")
    if not found or found["total"] is None or found["stale"]:
        return missing(f"Không có lần chốt khán giả “{audience}” dùng được trên mặt bằng hiện tại")
    # khu đang xem gọi lối là 3, trên web và ở cả khán đài thì gọi là A3: nhận cả hai
    names = {door(f"{place}-{d}").lower(): d for d in layout["exits"]} if place else {}
    names |= {d.lower(): d for d in layout["exits"]}
    blocked = [names.get(door(re.sub(r"^lối\s+", "", d.strip(), flags=re.I)).lower(), d) for d in blocked]
    if wrong := [d for d in blocked if d not in layout["exits"]]:
        return missing(f"Không có lối tên “{', '.join(wrong)}”. Các lối theo thứ tự từ đầu tới cuối: {', '.join(layout['exits'])}") | {
            "next": "Người dùng nói theo vị trí như lối đầu, lối cuối thì chọn tên theo thứ tự trên rồi gọi lại draft ngay. Còn lại thì hỏi người dùng muốn chặn lối nào"}
    if len(set(blocked)) == len(layout["exits"]):
        return missing("Phải còn ít nhất một lối mở")
    return {"about": "bản nháp, chưa lưu", "needs_confirmation": True, "people": found["simulated"],
            "scenario": {"name": name, "headcount_id": found["id"], "blocked": sorted(set(blocked))}}


# cả khán đài
def door(code: str) -> str:
    """Tên lối đọc như trên web: A-3 thành A3, VIP-1 thành VIP 1, A-xe-lan-1 thành Khoang xe lăn 1 khu A."""
    if bay := re.fullmatch(r"(?:(\w+)-)?xe-lan-(\d+)", code):
        return f"Khoang xe lăn {bay[2]}" + (f" khu {bay[1]}" if bay[1] else "")
    return re.sub(r"^(\w)-", r"\1", code).replace("-", " ", 1)


def read_name(name: str) -> str:
    return re.sub(r"\b(?!KB-)[A-Z]+-\d", lambda m: door(m[0]), name)


def way_of(o: dict) -> str:
    return "led" if o["led"] else "plan" if o.get("plan") else "first" if o.get("first") else "nearest"


def done(o: dict) -> list[dict]:
    return [r for r in o["runs"] if r["status"] == "done"]


def clear(run: dict) -> bool:
    """Mọi người đã ra, không kể những người còn lại vì chính chỗ cháy hoặc vật rơi."""
    return run["remaining"] == 0 or bool(run["incident"]) and run["remaining"] == accounted(run["incident"])


def usual(o: dict) -> bool:
    return not o["stale"] and not o["old_core"] and o["share"] == 1 and any(r["status"] not in ("failed", "canceled") for r in o["runs"])


def whole_options(w: Workflow) -> list[dict]:
    """Các phương án của cả khán đài, mới nhất trước. Cùng một khán đài có thể được nạp thêm một mặt bằng khác, ví dụ mặt bằng có chỗ cho xe lăn:
    kịch bản nào mặt bằng đang xem không có thì lấy ở mặt bằng kia và đánh dấu elsewhere."""
    def shape(at: Workflow) -> list:
        return sorted((p["code"], p.get("x"), p.get("y"), p.get("turn"), s.facts.get("design_seats")) for s in at.tier_stands() for p in [s.facts["place"]])
    mine, here = w.tier_options(), shape(w)
    have = {number(o) for o in mine if usual(o)}
    homes = {s.venue_id: s.id for s in w.product_stands() if (s.facts or {}).get("place")}
    homes.pop(w.product_stand()[0].venue_id, None)
    for key in homes.values():
        if here and shape(at := Workflow(w.s, w.actor, key)) == here:
            mine += [o | {"elsewhere": True} for o in at.tier_options() if number(o) is not None and number(o) not in have]
    return mine


def whole(w: Workflow, scenario: str) -> tuple[str, dict]:
    """(tên, {cách đi: phương án nhiều lượt xong nhất}). Có bản chạy đủ người bằng lõi hiện tại thì không lấy bản cũ."""
    every = whole_options(w)
    good = [o for o in every if usual(o)]
    try:
        name = named(good, scenario, read_name)["name"]
    except Missing:
        name = named(every, scenario, read_name)["name"]
    have = {}
    for o in sorted([o for o in good if o["name"] == name] or [o for o in every if o["name"] == name], key=lambda o: -len(done(o))):
        have.setdefault(way_of(o), o)
    return read_name(name), have


def areas_of(w: Workflow) -> dict:
    return {s.facts["place"]["code"]: s.facts["place"].get("label") or s.name for s in w.tier_stands()}


def whole_stand(w: Workflow) -> dict:
    """Cả khán đài và từng khu như Khu A, Khu B: số ghế, lối ra, mốc thời gian.
    limit_seconds: mọi người trong khu đó phải ra hết trong bao nhiêu giây."""
    areas = [{"name": a["facts"]["place"].get("label") or a["name"], "seats": len(a["layout"]["seats"]), "limit_seconds": a["facts"].get("limit"),
              "exits": [door(f"{a['facts']['place']['code']}-{d}") for d in a["layout"]["exits"]]} for a in w.tier()["areas"]]
    return {"about": "cả khán đài", "seats": sum(a["seats"] for a in areas), "areas": areas} if areas else missing("Chưa có khu nào đặt trên mặt bằng chung")


def whole_scenarios(w: Workflow) -> dict:
    """Danh sách kịch bản của cả khán đài, gồm KB-01 đến KB-05, và kết luận hiện có của từng cách đi."""
    every = whole_options(w)
    items = {}
    for o in [o for o in every if usual(o)] or every:
        s = items.setdefault(o["name"], {"name": read_name(o["name"]), "people": o["people"], "blocked_exits": [door(d) for d in o["shut"]],
                                         "old_core_or_layout": o["old_core"] or o["stale"], "other_layout": bool(o.get("elsewhere")), "results": {}})
        s["results"].setdefault(WAYS[way_of(o)], STATES[o["verdict"]["state"]])
    found = sorted(items.values(), key=lambda s: s["name"])
    return {"about": f"{len(found)} kịch bản của cả khán đài", "scenarios": found} if found else missing("Cả khán đài chưa có kịch bản nào đã chạy")


@said
def whole_result(w: Workflow, scenario: str, way: str = "nearest") -> dict:
    """Kết quả một kịch bản của cả khán đài. Gọi được bằng số hiệu, ví dụ KB-02.
    total_seconds: lúc người cuối ra, qua các lượt không còn ai kẹt. people_not_out: số người chưa ra được trong một lượt, gồm người ở đúng chỗ cháy
    hoặc vật rơi. runs_with_people_left: số lượt còn người kẹt vì lý do khác. to_other_area: số người sang lối của khu bên cạnh.
    Một lần gọi có đủ số của mọi khu. slowest_area: khu ra hết muộn nhất tính theo trung bình. over_limit_seconds: khu đó ra hết muộn hơn mốc
    trung bình bao nhiêu giây, không có nghĩa là trung bình không quá mốc."""
    name, have = whole(w, scenario)
    if not (o := have.get(way)):
        return missing(f"Kịch bản này chưa chạy cách {WAYS[way]}")
    runs, names, verdict = done(o), areas_of(w), o["verdict"]
    if not runs:
        return missing(f"Chưa có lượt nào xong. Tình trạng: {STATES[verdict['state']]}")
    times, left = [r["total_time"] for r in runs if clear(r)], [r["remaining"] for r in runs]
    warn = [*(["Mặt bằng đã đổi, kết quả chỉ để đối chiếu"] if o["stale"] else []),
            *(["Chạy bằng lõi mô phỏng cũ, cần chạy lại trước khi dùng"] if o["old_core"] else []),
            *(["Kịch bản này chạy trên một mặt bằng khác của cùng khán đài, số ghế khác mặt bằng đang xem"] if o.get("elsewhere") else []),
            *(["Chỉ chạy thử một phần khán giả, không dùng làm kết quả"] if o["share"] != 1 else []),
            *([f"Mới có {verdict['count']} lượt dùng được, cần ít nhất {verdict['needed']} lượt mới kết luận được"] if verdict["state"] == "few" else []),
            *([f"{o['stuck']} lượt còn người kẹt, không tính vào trung bình"] if o["stuck"] else []),
            *(f"Giờ của {names[c]} là ước tính tới chỗ xa hơn lối ra" for c, a in o["areas"].items() if "door" in a), *verdict["notes"]]
    late = {c: round(a["last_out"], 1) for c, a in o["areas"].items()}
    slowest = [names[c] for c, t in late.items() if t == max(late.values())]
    return {"about": f"{name}, {WAYS[way]}", "people": o["people"], "verdict": STATES[verdict["state"]], "runs_done": len(runs),
            "runs_everyone_out": len(times), "runs_with_people_left": o["stuck"], "total_seconds": spread(times), "people_not_out": spread(left),
            "areas": [{"name": names[c], "people": a["people"], "limit_seconds": a["limit"], "to_other_area": round(a["to_other"]),
                       "last_out_seconds": seconds({"mean": a["last_out"], "min": a["last_min"], "max": a["last_max"]}),
                       **({"over_limit_seconds": round(late[c] - a["limit"], 1)} if a["limit"] and late[c] > a["limit"] else {}),
                       "verdict": STATES[verdict["areas"][c]] if c in verdict["areas"] else None} for c, a in o["areas"].items()],
            **({"slowest_area": slowest[0]} if len(slowest) == 1 < len(late) else {}),
            "by_exit": {door(d): round(n) for d, n in o["exits"].items()}, "warnings": warn,
            "evidence": {"option": o["id"], "seeds": [r["seed"] for r in runs], "engine": runs[0]["engine_version"]}}


def spread(values: list) -> dict | None:
    return {"mean": round(sum(values) / len(values), 1), "min": round(min(values), 1), "max": round(max(values), 1)} if values else None


@said
def whole_compare(w: Workflow, scenario: str, first: str = "nearest", second: str = "plan") -> dict:
    """So hai cách đi của một kịch bản cả khán đài bằng các lượt cùng seed. Chỉ nói nhanh hơn khi mọi cặp lượt đều nhanh hơn và có từ 10 cặp.
    faster_by_seconds: cách nhanh hơn ra hết sớm hơn cách kia bao nhiêu giây, chỉ có khi đã kết luận được."""
    name, have = whole(w, scenario)
    return race(name, have, first, second, lambda o: {r["seed"]: r["total_time"] for r in done(o) if clear(r)})


@said
def whole_crowding(w: Workflow, scenario: str, way: str = "nearest", top: int = 5) -> dict:
    """Các chỗ phải chờ lâu nhất ở một kịch bản cả khán đài. Thời gian chờ là tổng của mọi người ở chỗ đó, trung bình một lượt."""
    name, have = whole(w, scenario)
    names, o = areas_of(w), have.get(way)
    spots = [(names[c], h) for c, each in (o["hotspots"] if o else {}).items() for h in each or []]
    if not spots:
        return missing("Chưa có kết quả chỗ ùn cho kịch bản và cách đi này")
    return {"about": f"{name}, {WAYS[way]}", "places": [
        {"place": f"{area}, {h['label'][0].lower()}{h['label'][1:]}", "wait_seconds_all_people": round(h["wait"], 1), "longest_queue_people": h["queue"], "dead_spot": h["dead"]}
        for area, h in sorted(spots, key=lambda s: -s[1]["wait"])[:max(1, min(top, 20))]], "evidence": {"option": o["id"]}}


def call(w: Workflow, tool: str, arguments: dict) -> dict:
    """Cửa duy nhất agent đi qua. Gọi sai hay không đủ quyền thì trả lý do, không làm hỏng cuộc trò chuyện."""
    if tool not in TOOLS:
        return missing(f"Không có hàm {tool}")
    try:
        return TOOLS[tool](w, **arguments)
    except TypeError:
        return missing(f"Gọi {tool} thiếu hoặc sai tham số")
    except HTTPException as e:
        return missing(str(e.detail))


TOOLS = {f.__name__: f for f in (stand, scenarios, result, compare, crowding, audience, audience_at, exits, draft,
                                     whole_stand, whole_scenarios, whole_result, whole_compare, whole_crowding)}

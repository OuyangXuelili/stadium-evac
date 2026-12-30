"""Các hàm để agent tra số liệu và soạn kịch bản nháp. Không hàm nào ghi vào database. Chưa nối mô hình ngôn ngữ nào.

Agent chỉ được nói số có trong kết quả trả về ở đây. Không có số thì hàm trả about = "chưa có" kèm lý do, agent nói lại đúng
như vậy, không tự ước lượng. Hàm nào cũng đi qua Workflow nên theo đúng quyền và đúng khu của người đang hỏi.

Nhận: câu hỏi đã tách thành tham số. Trả: số liệu có nguồn, hoặc lý do chưa có."""
from collections import Counter

from fastapi import HTTPException

from audience import headcount as counting
from workflow import Workflow

MODES = {"nearest": "khán giả tự đi", "plan": "theo phiếu", "led": "LED đổi hướng"}
PEOPLE = {"adult": "người lớn", "young": "người trẻ", "older": "người già", "child": "trẻ em",
          "assisted": "người cần đi kèm", "wheelchair": "người dùng xe lăn"}
STATES = {"running": "đang chạy", "stuck": "không đạt, có lượt có người không ra được", "failed": "chưa đủ kết quả, có lượt lỗi hoặc đã hủy",
          "over": "không đạt, có lượt vượt mốc", "few": "chưa kết luận, chưa đủ số lượt", "unsure": "chưa kết luận, cần chạy thêm",
          "noted": "đạt, có việc cần xem lại", "ok": "đạt", "done": "đã chạy, không có mốc để so"}


def missing(why: str) -> dict:
    return {"about": "chưa có", "why": why}


def seconds(spread: dict | None) -> dict | None:
    return spread and {k: round(v, 1) for k, v in spread.items()}


def pick(w: Workflow, name: str) -> dict | None:
    """Kịch bản theo mã hoặc đúng tên. Không đoán tên gần giống, để không trả số của kịch bản khác."""
    return next((s for s in w.scenarios() if name in (s["id"], s["name"])), None)


def options(w: Workflow, scenario_id: str) -> dict:
    """Lần chạy mới nhất của từng cách đi, không gồm các lần có đặt thứ tự ra trước."""
    found = {}
    for o in w.options(scenario_id):  # mới nhất trước
        if not o["request"].get("priority"):
            found.setdefault(o["request"]["mode"], o)
    return found


def stand(w: Workflow) -> dict:
    """Khu khán đài đang xem: số ghế, lối ra, mốc thời gian, nguồn và các điểm chưa chắc."""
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


def result(w: Workflow, scenario: str, mode: str = "nearest") -> dict:
    """Kết quả của một kịch bản với một cách đi: nearest, plan hoặc led."""
    found = pick(w, scenario)
    if not found:
        return missing(f"Không có kịch bản tên “{scenario}”")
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


def compare(w: Workflow, scenario: str, first: str = "nearest", second: str = "plan") -> dict:
    """So hai cách đi bằng các lượt cùng seed. Chỉ nói nhanh hơn khi mọi cặp lượt đều nhanh hơn và có từ 10 cặp."""
    found = pick(w, scenario)
    if not found:
        return missing(f"Không có kịch bản tên “{scenario}”")
    have = options(w, found["id"])
    if lack := [MODES.get(m, m) for m in (first, second) if m not in have]:
        return missing(f"Kịch bản này chưa chạy cách {' và '.join(lack)}")
    cores = {r["engine_version"] for m in (first, second) for r in have[m]["runs"]}
    if len(cores) > 1:
        return missing("Hai cách đi chạy bằng hai bản lõi khác nhau nên không so được, cần chạy lại")
    times = [{r["seed"]: r["summary"]["total_time"] for r in have[m]["runs"] if r["status"] == "done" and not r["remaining"]} for m in (first, second)]
    gaps = [times[0][s] - times[1][s] for s in sorted(times[0].keys() & times[1].keys())]
    if not gaps:
        return missing("Chưa có cặp lượt cùng seed nào đều ra hết")
    needed = have[first]["verdict"]["needed"]
    faster = second if all(g > 0 for g in gaps) else first if all(g < 0 for g in gaps) else None
    return {"about": f"{found['name']}: {MODES[first]} so với {MODES[second]}", "pairs": len(gaps),
            "conclusion": f"chưa kết luận, mới có {len(gaps)} cặp lượt, cần {needed}" if len(gaps) < needed
            else f"{MODES[faster]} nhanh hơn ở mọi cặp lượt" if faster else "chưa kết luận, có cặp nhanh hơn, có cặp chậm hơn",
            "seconds_saved_by_second": {"mean": round(sum(gaps) / len(gaps), 1), "min": round(min(gaps), 1), "max": round(max(gaps), 1)},
            "evidence": {MODES[m]: have[m]["id"] for m in (first, second)}}


def crowding(w: Workflow, scenario: str, mode: str = "nearest", top: int = 5) -> dict:
    """Các chỗ phải chờ lâu nhất. Thời gian chờ là tổng của mọi người ở chỗ đó, trung bình một lượt."""
    found = pick(w, scenario)
    option = found and options(w, found["id"]).get(mode)
    spots = option and option["stats"] and option["stats"]["hotspots"]
    if not spots:
        return missing("Chưa có kết quả chỗ ùn cho kịch bản và cách đi này")
    return {"about": f"{found['name']}, {MODES[mode]}", "places": [
        {"place": h["label"], "wait_seconds_all_people": h["wait"], "longest_queue_people": h["queue"], "dead_spot": h["dead"]}
        for h in sorted(spots, key=lambda h: -h["wait"])[:max(1, min(top, 20))]], "evidence": {"option": option["id"]}}


def head(w: Workflow, name: str) -> dict | None:
    return next((h for h in w.headcounts() if name in (h["id"], h["name"])), None)


def audience(w: Workflow, name: str | None = None) -> dict:
    """Số khán giả đã chốt theo nhóm. Không nêu tên thì lấy lần chốt mới nhất."""
    found = head(w, name) if name else next(iter(w.headcounts()), None)
    if not found:
        return missing(f"Không có lần chốt khán giả tên “{name}”" if name else "Chưa chốt khán giả lần nào")
    if found["total"] is None:
        return missing("Vé và camera lệch nhau, kỹ sư chưa chọn số để chốt")
    return {"about": found["name"], "people": found["total"], "simulated": found["simulated"], "sold": found["sold"], "scanned": found["scanned"],
            "camera": found["camera"], "groups": {PEOPLE[g]: n for g, n in found["groups"].items()}, "old_layout": found["stale"],
            "warnings": found["notes"], "evidence": {"headcount": found["id"]}}


def audience_at(w: Workflow, name: str, at: str) -> dict:
    """Ai đang ở đâu lúc xảy ra sự cố, theo file sự kiện. at: giờ:phút, ví dụ 19:45."""
    found = head(w, name)
    if not found:
        return missing(f"Không có lần chốt khán giả tên “{name}”")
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


def exits(w: Workflow, scenario: str) -> dict:
    """Phiếu đề xuất của kịch bản đưa bao nhiêu người ra mỗi lối. Đây là đề xuất, chưa phải kết quả mô phỏng."""
    found = pick(w, scenario)
    if not found:
        return missing(f"Không có kịch bản tên “{scenario}”")
    rows = w.guests(found["id"])
    return {"about": f"{found['name']}, phiếu đề xuất", "people": sum(not r["staff_escort"] for r in rows),
            "by_exit": dict(sorted(Counter(r["suggested_exit"] for r in rows if not r["staff_escort"]).items())),
            "need_staff": sum(bool(r["staff_escort"]) for r in rows), "blocked_exits": found["blocked"], "evidence": {"scenario": found["id"]}}


def draft(w: Workflow, name: str, audience: str, blocked: list[str]) -> dict:
    """Soạn kịch bản nháp. Không lưu, không chạy: người dùng xem rồi tự bấm tạo."""
    found, layout = head(w, audience), w.product()["layout"]
    if not found or found["total"] is None or found["stale"]:
        return missing(f"Không có lần chốt khán giả “{audience}” dùng được trên mặt bằng hiện tại")
    if wrong := [d for d in blocked if d not in layout["exits"]]:
        return missing(f"Không có lối {', '.join(wrong)}. Các lối: {', '.join(layout['exits'])}")
    if len(set(blocked)) == len(layout["exits"]):
        return missing("Phải còn ít nhất một lối mở")
    return {"about": "bản nháp, chưa lưu", "needs_confirmation": True, "people": found["simulated"],
            "scenario": {"name": name, "headcount_id": found["id"], "blocked": sorted(set(blocked))}}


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


TOOLS = {f.__name__: f for f in (stand, scenarios, result, compare, crowding, audience, audience_at, exits, draft)}

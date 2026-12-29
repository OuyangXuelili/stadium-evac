"""Các luật kiểm tra sự kiện. Engine không báo các lỗi này nên phải tự bắt trước khi ghi.
Chạy riêng file này để thử: mỗi chuỗi sự kiện cố tình làm sai phải bị bắt."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

VN = timezone(timedelta(hours=7))
EVENT_TYPES = ("ticket_scan", "face_scan", "seat_enter", "seat_leave")


def check_events(events, tickets, match_day):
    """Trả về danh sách (mã vé, lý do). Danh sách trống là đạt. match_day: ngày diễn ra trận, dạng 2026-12-31."""
    start = datetime.fromisoformat(match_day).replace(tzinfo=VN)
    end = start + timedelta(days=2)  # engine nhận tới hết ngày hôm sau
    sold = {t["ticket_id"] for t in tickets if t["status"] == "sold"}
    errors, by_ticket = [], defaultdict(list)
    id_count = Counter(e["event_id"] for e in events)
    for e in events:
        code, at = e["ticket_id"], e["occurred_at"]
        if id_count[e["event_id"]] > 1:
            errors.append((code, "trùng event_id"))
        if code not in sold:
            errors.append((code, "vé không có hoặc đã hủy"))
        elif e["event_type"] not in EVENT_TYPES:
            errors.append((code, f"sai loại sự kiện: {e['event_type']}"))
        elif at.tzinfo is None:
            errors.append((code, "giờ thiếu múi giờ"))
        elif not start <= at < end:
            errors.append((code, "giờ nằm ngoài trận"))
        else:
            by_ticket[code].append(e)
    for code, chain in by_ticket.items():
        scanned = seated = False
        for e in sorted(chain, key=lambda e: (e["occurred_at"], EVENT_TYPES.index(e["event_type"]))):
            kind = e["event_type"]
            if kind == "ticket_scan":
                if scanned:
                    errors.append((code, "quét vé hai lần"))
                scanned = True
            elif not scanned:
                errors.append((code, f"{kind} khi chưa quét vé"))
            elif kind == "seat_enter":
                if seated:
                    errors.append((code, "vào ghế hai lần liền"))
                seated = True
            elif kind == "seat_leave":
                if not seated:
                    errors.append((code, "rời ghế khi chưa vào ghế"))
                seated = False
    return errors


if __name__ == "__main__":
    day = "2026-12-31"
    tickets = [{"ticket_id": "V1", "status": "sold"}, {"ticket_id": "V2", "status": "cancelled"}]

    def chain(*steps, code="V1"):  # steps: "18:00 ticket_scan"
        return [{"event_id": n, "ticket_id": code, "event_type": s.split()[1], "occurred_at": datetime.fromisoformat(f"{day}T{s.split()[0]}:00+07:00")}
                for n, s in enumerate(steps, 1)]

    good = chain("18:00 ticket_scan", "18:01 face_scan", "18:10 seat_enter", "19:30 seat_leave", "19:40 seat_enter")
    must_catch = {
        "trùng event_id": [e | {"event_id": 1} for e in good],
        "vé không có hoặc đã hủy": chain("18:00 ticket_scan", code="V2"),
        "sai loại sự kiện": chain("18:00 gate_pass"),
        "giờ thiếu múi giờ": [e | {"occurred_at": e["occurred_at"].replace(tzinfo=None)} for e in chain("18:00 ticket_scan")],
        "giờ nằm ngoài trận": [e | {"occurred_at": e["occurred_at"] + timedelta(days=5)} for e in chain("18:00 ticket_scan")],
        "quét vé hai lần": chain("18:00 ticket_scan", "18:05 ticket_scan"),
        "seat_enter khi chưa quét vé": chain("18:00 seat_enter", "18:05 ticket_scan"),
        "vào ghế hai lần liền": chain("18:00 ticket_scan", "18:05 seat_enter", "18:06 seat_enter"),
        "rời ghế khi chưa vào ghế": chain("18:00 ticket_scan", "18:05 seat_leave"),
    }
    failed = 0
    for name, bad in must_catch.items():
        ok = any(name in reason for _, reason in check_events(bad, tickets, day))
        failed += not ok
        print("ĐẠT " if ok else "TRƯỢT", "bắt được:", name)
    ok = check_events(good, tickets, day) == []
    failed += not ok
    print("ĐẠT " if ok else "TRƯỢT", "cho qua: chuỗi đúng, rời ghế rồi quay lại")
    raise SystemExit(bool(failed))

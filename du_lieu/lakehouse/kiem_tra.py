"""Các luật kiểm tra vé. Iceberg không tự chặn dữ liệu sai nên phải chạy trước khi ghi vào kho."""
from collections import Counter

AGE_GROUPS = {"child", "young", "adult", "older"}


def check_tickets(tickets, seats):
    """Trả về danh sách (mã vé, lý do). Danh sách trống là đạt."""
    seats = {s["seat_id"]: s for s in seats}
    by_id = {t["ticket_id"]: t for t in tickets}
    # vé của người đi cùng có thể ghi ở một trong hai vé, nên phải tra cả chiều ngược lại
    named_by = {t["companion_ticket_id"]: t for t in tickets if t["companion_ticket_id"] and t["status"] == "sold"}
    sold = [t for t in tickets if t["status"] == "sold"]
    id_count = Counter(t["ticket_id"] for t in tickets)
    seat_count = Counter(t["seat_id"] for t in sold)
    customer_count = Counter(t["customer_id"] for t in sold)
    errors = []
    for t in tickets:
        code, seat = t["ticket_id"], seats.get(t["seat_id"])
        if id_count[code] > 1:
            errors.append((code, "trùng mã vé"))
        if t["age_group"] not in AGE_GROUPS:
            errors.append((code, f"sai nhóm tuổi: {t['age_group']}"))
        if t["status"] not in ("sold", "cancelled"):
            errors.append((code, f"sai trạng thái: {t['status']}"))
        if seat is None:
            errors.append((code, "ghế không tồn tại"))
        elif t["seat_class"] != seat["seat_class"]:
            errors.append((code, f"vé {t['seat_class']} nhưng ghế {seat['seat_class']}"))
        if t["status"] == "sold" and seat_count[t["seat_id"]] > 1:
            errors.append((code, "hai vé một ghế"))
        if t["status"] == "sold" and customer_count[t["customer_id"]] > 1:
            errors.append((code, "một khách hai vé"))
        companion_id = t["companion_ticket_id"]
        if companion_id and (companion_id == code or companion_id not in by_id):
            errors.append((code, "vé đi kèm không hợp lệ"))
        companion = by_id.get(companion_id) or named_by.get(code)
        if t["status"] == "sold" and t["age_group"] == "child" and (
                companion is None or companion["status"] != "sold" or companion["age_group"] == "child"):
            errors.append((code, "trẻ em đi một mình"))
    return errors


if __name__ == "__main__":
    seats = [{"seat_id": 1, "seat_class": "standard"}, {"seat_id": 2, "seat_class": "standard"}, {"seat_id": 3, "seat_class": "vip"}]
    good = {"ticket_id": "V1", "seat_id": 1, "customer_id": 1, "seat_class": "standard", "age_group": "adult",
            "companion_ticket_id": None, "status": "sold"}
    second = good | {"ticket_id": "V2", "seat_id": 2, "customer_id": 2}
    child = second | {"age_group": "child"}
    must_catch = {
        "hai vé một ghế": (good, second | {"seat_id": 1}),
        "trùng mã vé": (good, second | {"ticket_id": "V1"}),
        "một khách hai vé": (good, second | {"customer_id": 1}),
        "vé standard nhưng ghế vip": (good, second | {"seat_id": 3}),
        "sai nhóm tuổi": (good, second | {"age_group": "baby"}),
        "sai trạng thái": (good, second | {"status": "done"}),
        "ghế không tồn tại": (good, second | {"seat_id": 99}),
        "vé đi kèm không hợp lệ": (good, second | {"companion_ticket_id": "V9"}),
        "trẻ em đi một mình": (good, child),
    }
    must_pass = {
        "hai vé đúng": (good, second),
        "trẻ em có người lớn đi cùng, ghi ở vé trẻ em": (good, child | {"companion_ticket_id": "V1"}),
        "trẻ em có người lớn đi cùng, ghi ở vé người lớn": (good | {"companion_ticket_id": "V2"}, child),
        "ghế của vé đã hủy được bán lại": (good | {"status": "cancelled"}, second | {"seat_id": 1}),
    }
    failed = 0
    for name, pair in must_catch.items():
        ok = any(name in reason for _, reason in check_tickets(pair, seats))
        failed += not ok
        print("ĐẠT " if ok else "TRƯỢT", "bắt được:", name)
    for name, pair in must_pass.items():
        ok = check_tickets(pair, seats) == []
        failed += not ok
        print("ĐẠT " if ok else "TRƯỢT", "cho qua:", name)
    raise SystemExit(bool(failed))

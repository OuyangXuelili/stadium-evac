"""Tạo khách và vé giả lập cho 3.621 ghế, kiểm tra rồi ghi vào lakehouse."""
import random
from collections import Counter
from datetime import date

from kho import FIRST_CUSTOMER, MATCH_DAY, MATCH_ID, open_store, read, write
from kiem_tra import check_tickets

random.seed(2026)  # chạy lại vẫn ra đúng các vé này
# Nguồn của các tỉ lệ: xem NGUON-THONG-SO.md
CHILD, YOUNG, OLDER = 0.06, 0.29, 0.12  # còn lại là người lớn
ASSISTED = 0.01  # người cần người đi cùng

store = open_store()
seats = sorted(read(store, "seats"), key=lambda s: s["seat_id"])
by_place = {(s["block"], s["row"], s["seat_number"]): s["seat_id"] for s in seats}

# 1. Trẻ em và người cần đi kèm ngồi cạnh một người lớn
assisted = round(len(seats) * ASSISTED)
others = len(seats) - assisted
people, pairs = {}, {}  # seat_id -> (nhóm tuổi, hỗ trợ); seat_id -> ghế người đi cùng
shuffled = seats[:]
random.shuffle(shuffled)
need_companion = [("adult", "assisted")] * assisted + [("child", "")] * round(others * CHILD)
for s in shuffled:
    if not need_companion:
        break
    beside = by_place.get((s["block"], s["row"], s["seat_number"] + 1))
    if s["seat_id"] in people or beside is None or beside in people:
        continue
    people[s["seat_id"]], people[beside] = need_companion.pop(0), ("adult", "")
    pairs[s["seat_id"]] = beside
assert not need_companion, "Không đủ ghế cạnh nhau"

# 2. Các ghế còn lại
groups = ["young"] * round(others * YOUNG) + ["older"] * round(others * OLDER)
free = [s["seat_id"] for s in shuffled if s["seat_id"] not in people]
groups += ["adult"] * (len(free) - len(groups))
people |= {seat_id: (group, "") for seat_id, group in zip(free, groups)}

# 3. Thành hai bảng customers và tickets
ticket_id = lambda seat_id: f"V{seat_id:05}"
customers = [{"customer_id": FIRST_CUSTOMER + s["seat_id"], "support": people[s["seat_id"]][1]} for s in seats]
tickets = [{"match_id": MATCH_ID, "ticket_id": ticket_id(s["seat_id"]), "seat_id": s["seat_id"], "customer_id": FIRST_CUSTOMER + s["seat_id"],
            "seat_class": s["seat_class"], "age_group": people[s["seat_id"]][0], "companion_ticket_id": ticket_id(pairs[s["seat_id"]]) if s["seat_id"] in pairs else None,
            "status": "sold", "updated_at": None} for s in seats]  # updated_at chỉ có khi vé được sửa hoặc hủy

errors = check_tickets(tickets, seats)
if errors:
    raise SystemExit(f"Không ghi gì, có {len(errors)} lỗi. Ví dụ: {errors[:5]}")

matches = [{"match_id": MATCH_ID, "match_date": date.fromisoformat(MATCH_DAY)}]
for table, rows in {"matches": matches, "customers": customers, "tickets": tickets}.items():
    print(f"evac.{table}, trận {MATCH_ID}: đọc lại được {write(store, table, rows)} dòng")
print("Nhóm tuổi:", dict(Counter(t["age_group"] for t in tickets)))
print("Cần người đi cùng:", assisted, "| Số cặp:", len(pairs))

"""Tạo sự kiện giả lập cho từng vé: quét vé, quét mặt, vào ghế, rời ghế. Kiểm tra rồi ghi vào lakehouse."""
import random
from collections import Counter
from datetime import datetime, timedelta, timezone

from kho import MATCH_DAY, MATCH_ID, open_store, read, write
from kiem_su_kien import EVENT_TYPES, VN, check_events

random.seed(2026)
# Các số dưới đây đều là GIẢ ĐỊNH, chưa có nguồn. Bóng lăn lúc 19:00.
GATES_OPEN, BUSIEST, LAST_ENTRY = 90, 30, -10  # số phút trước giờ bóng lăn
ATTENDANCE = 0.95  # tỉ lệ khách có vé và tới sân
LEAVE_SEAT = 0.08  # tỉ lệ khách rời ghế trong trận
COME_BACK = 0.70   # trong số đó, bao nhiêu người đã quay lại
kick_off = datetime.fromisoformat(f"{MATCH_DAY}T19:00:00").replace(tzinfo=VN)

store = open_store()
tickets = sorted(read(store, "tickets"), key=lambda t: t["ticket_id"])
sold = [t for t in tickets if t["status"] == "sold"]

# 1. Hai người đi cùng thì tới cùng lúc, cùng cổng
groups, placed = [], set()
for t in sorted(sold, key=lambda t: t["companion_ticket_id"] is None):  # các cặp trước
    if t["ticket_id"] not in placed:
        together = [t["ticket_id"]] + ([t["companion_ticket_id"]] if t["companion_ticket_id"] else [])
        groups.append(together)
        placed.update(together)

# 2. Mỗi nhóm một chuỗi sự kiện
events = []
for together in groups:
    if random.random() > ATTENDANCE:
        continue
    gate = f"C{random.randint(1, 4)}"
    scan = kick_off - timedelta(minutes=random.triangular(LAST_ENTRY, GATES_OPEN, BUSIEST))
    sit = scan + timedelta(minutes=random.uniform(3, 12))
    chain = [("ticket_scan", scan, gate), ("face_scan", scan + timedelta(seconds=random.randint(5, 20)), gate), ("seat_enter", sit, None)]
    if random.random() < LEAVE_SEAT:
        leave = kick_off + timedelta(minutes=random.uniform(25, 40))
        chain.append(("seat_leave", leave, None))
        if random.random() < COME_BACK:
            chain.append(("seat_enter", leave + timedelta(minutes=random.uniform(3, 10)), None))
    for ticket_id in together:
        events += [{"ticket_id": ticket_id, "event_type": kind, "occurred_at": at.replace(microsecond=0).astimezone(timezone.utc), "location": place}
                   for kind, at, place in chain]

# event_id tăng dần theo thời gian, để biết đã gửi tới đâu
events.sort(key=lambda e: (e["occurred_at"], EVENT_TYPES.index(e["event_type"]), e["ticket_id"]))
events = [{"match_id": MATCH_ID, "event_id": n} | e for n, e in enumerate(events, 1)]

errors = check_events(events, tickets, MATCH_DAY)
if errors:
    raise SystemExit(f"Không ghi gì, có {len(errors)} lỗi. Ví dụ: {errors[:5]}")

print(f"evac.events, trận {MATCH_ID}: đọc lại được {write(store, 'events', events)} dòng")
print("Theo loại:", dict(Counter(e["event_type"] for e in events)))

# 3. Số của mình, để so với engine sau khi gửi
area_name = {a["area_id"]: a["name"] for a in read(store, "areas")}
area_of_seat = {s["seat_id"]: area_name[s["area_id"]] for s in read(store, "seats")}
area_of_ticket = {t["ticket_id"]: area_of_seat[t["seat_id"]] for t in sold}
entered = Counter(area_of_ticket[code] for code in {e["ticket_id"] for e in events})
for area, count in Counter(area_of_ticket.values()).items():
    print(f"Khu {area}: {count} vé, {entered[area]} đã vào")

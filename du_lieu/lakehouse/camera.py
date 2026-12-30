"""Tạo số đếm camera giả lập ở từng lối ra, mỗi khoảng 15 phút. Kiểm tra rồi ghi vào lakehouse. Chạy sau su_kien.py.

Số đếm suy từ chính các sự kiện: vào ghế thì trước đó đi vào qua lối của mình, rời ghế thì sau đó đi ra qua lối ấy."""
import json
import random
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from kho import MATCH_DAY, MATCH_ID, open_store, read, write
from kiem_camera import check_camera, net_by_area
from kiem_su_kien import VN

random.seed(2026)
STEP = timedelta(minutes=15)
# Hai số dưới đây là GIẢ ĐỊNH, chưa có nguồn
WALK = (0.5, 1.4)  # số phút đi giữa camera ở lối ra và ghế
MISSED = 0.01      # tỉ lệ lượt đi qua mà camera đếm sót
file = Path(__file__).parents[2] / "mat_bang" / "mat-bang.json"  # mục exits giống hệt GET /seat-map của engine

store = open_store()
seats = {s["seat_id"]: s for s in read(store, "seats")}
area_name = {a["area_id"]: a["name"] for a in read(store, "areas")}
sold = {t["ticket_id"]: seats[t["seat_id"]] for t in read(store, "tickets") if t["status"] == "sold"}
events = sorted(read(store, "events"), key=lambda e: e["event_id"])

# 1. Khối thứ mấy của khu thì đi lối thứ mấy, vì engine chia khối theo lối bậc gần nhất
area_of_exit = {e["exit_id"]: e["area"] for e in json.loads(file.read_text(encoding="utf-8"))["exits"]}
exit_of_block = {}
for area_id, area in area_name.items():
    blocks = sorted({s["block"] for s in seats.values() if s["area_id"] == area_id})
    exits = sorted((e for e, a in area_of_exit.items() if a == area), key=lambda e: int(e.rsplit("-", 1)[1]))
    assert len(blocks) == len(exits), f"Khu {area}: {len(blocks)} khối nhưng {len(exits)} lối"
    exit_of_block |= dict(zip(blocks, exits))

# 2. Mỗi lần vào ghế hoặc rời ghế là một lượt đi qua camera
walk = {ticket_id: timedelta(minutes=random.uniform(*WALK)) for ticket_id in sorted(sold)}
midnight = datetime.fromisoformat(MATCH_DAY).replace(tzinfo=VN)
passed = []  # (lối, khoảng 15 phút thứ mấy trong ngày, cột)
for e in events:
    if e["event_type"] not in ("seat_enter", "seat_leave"):
        continue
    into = e["event_type"] == "seat_enter"
    at = e["occurred_at"] + (-walk[e["ticket_id"]] if into else walk[e["ticket_id"]])
    passed.append((exit_of_block[sold[e["ticket_id"]]["block"]], (at - midnight) // STEP, "count_in" if into else "count_out"))
seen = Counter(p for p in passed if random.random() >= MISSED)

# 3. Mỗi lối đủ mọi khoảng từ lượt đầu tới lượt cuối. Khoảng không có ai vẫn ghi số 0, để phân biệt với camera hỏng
slots = range(min(n for _, n, _ in passed), max(n for _, n, _ in passed) + 1)
rows = [{"match_id": MATCH_ID, "exit_id": door, "start_time": midnight + n * STEP, "end_time": midnight + (n + 1) * STEP,
         "count_in": seen[door, n, "count_in"], "count_out": seen[door, n, "count_out"], "updated_at": None}  # chỉ có khi số đếm được sửa
        for door in area_of_exit for n in slots]

entered = Counter(area_name[sold[code]["area_id"]] for code in {e["ticket_id"] for e in events})
errors = check_camera(rows, area_of_exit, entered, MATCH_DAY)
if errors:
    raise SystemExit(f"Không ghi gì, có {len(errors)} lỗi. Ví dụ: {errors[:5]}")

print(f"evac.camera, trận {MATCH_ID}: đọc lại được {write(store, 'camera', rows)} dòng")
print(f"{len(area_of_exit)} lối, mỗi lối {len(slots)} khoảng 15 phút, từ {rows[0]['start_time']:%H:%M} tới {rows[-1]['end_time']:%H:%M}")
for door in area_of_exit:
    print(f"Lối {door}: vào {sum(r['count_in'] for r in rows if r['exit_id'] == door)}, ra {sum(r['count_out'] for r in rows if r['exit_id'] == door)}")
net = net_by_area(rows, area_of_exit)
for area in area_name.values():
    print(f"Khu {area}: camera {net[area]}, đã vào {entered[area]}, lệch {(net[area] - entered[area]) / entered[area]:+.1%}")

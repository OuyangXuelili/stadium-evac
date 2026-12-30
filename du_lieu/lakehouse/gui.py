"""Đọc vé, sự kiện và số đếm camera từ lakehouse, gửi sang engine của Quang qua API.

    gui.py <mã đợt>        gửi thử, engine không ghi gì
    gui.py <mã đợt> --that gửi thật rồi so số người từng khu
Khóa ghi được hỏi khi chạy, không lưu vào file nào."""
import json
import os
import sys
from collections import Counter
from getpass import getpass

import requests
from kho import MATCH_DAY, MATCH_ID, open_store, read
from kiem_camera import TOLERANCE, check_camera, net_by_area
from kiem_su_kien import check_events
from kiem_tra import check_tickets

INTAKE, REAL = sys.argv[1], "--that" in sys.argv
SERVER = os.environ.get("EVAC_MAY", "http://127.0.0.1:8080")
KEY = os.environ.get("EVAC_KHOA_GHI") or getpass("Khóa ghi (gõ hoặc dán sẽ không hiện): ").strip()

# 1. Đọc từ lakehouse
store = open_store()
area_name = {a["area_id"]: a["name"] for a in read(store, "areas")}
seats = {s["seat_id"]: s for s in read(store, "seats")}
support = {c["customer_id"]: c["support"] for c in read(store, "customers")}
tickets, events = read(store, "tickets"), read(store, "events")
camera = read(store, "camera") if store.table_exists("evac.camera") else []
if not camera:
    raise SystemExit(f"Trận {MATCH_ID} chưa có số đếm camera. Hãy chạy camera.py trước")

ticket_rows = []
for t in tickets:
    s = seats[t["seat_id"]]
    ticket_rows.append({"ticket_id": t["ticket_id"], "area": area_name[s["area_id"]], "block": s["block"], "row": s["row"],
                        "seat_number": s["seat_number"], "age_group": t["age_group"], "seat_class": t["seat_class"],
                        "support": support[t["customer_id"]], "companion_ticket_id": t["companion_ticket_id"], "status": t["status"],
                        "updated_at": t["updated_at"] and t["updated_at"].isoformat()})
# match_id và event_id chỉ dùng trong lakehouse, không gửi
event_rows = [{"ticket_id": e["ticket_id"], "event_type": e["event_type"], "occurred_at": e["occurred_at"].isoformat(), "location": e["location"]} for e in events]
camera_rows = [{"exit_id": c["exit_id"], "start_time": c["start_time"].isoformat(), "end_time": c["end_time"].isoformat(), "count_in": c["count_in"],
                "count_out": c["count_out"], "updated_at": c["updated_at"] and c["updated_at"].isoformat()} for c in camera]
print(f"Đọc trận {MATCH_ID} từ lakehouse: {len(ticket_rows)} vé, {len(event_rows)} sự kiện, {len(camera_rows)} dòng camera")


def call(method, path, body=None):
    try:
        r = requests.request(method, f"{SERVER}/api/v1/intakes/{INTAKE}/{path}", json=body, headers={"X-API-Key": KEY}, timeout=120)
    except requests.ConnectionError:
        raise SystemExit(f"Chưa gọi được engine ở {SERVER}. Hãy bật Docker của engine trước") from None
    if r.status_code != 200:
        raise SystemExit(f"Engine trả lỗi {r.status_code}: {r.text[:400]}")
    return r.json()


def find(reply, key):
    """Mọi giá trị mang tên key, nằm ở đâu trong câu trả lời cũng được. Không thấy thì dừng, không coi là đạt."""
    def walk(x):
        if isinstance(x, dict):
            yield from (v for k, v in x.items() if k == key)
        for child in x.values() if isinstance(x, dict) else x if isinstance(x, list) else []:
            yield from walk(child)
    found = list(walk(reply))
    if not found:
        raise SystemExit(f"Câu trả lời của engine không có {key}: {json.dumps(reply, ensure_ascii=False)[:800]}")
    return found


# 2. Tự kiểm tra lại, vì dữ liệu trong kho có thể đã bị sửa. Danh sách lối ra lấy từ engine
area_of_exit = {e["exit_id"]: e["area"] for e in call("GET", "seat-map")["exits"]}
area_of_ticket = {r["ticket_id"]: r["area"] for r in ticket_rows if r["status"] == "sold"}
errors = check_tickets(tickets, list(seats.values())) + check_events(events, tickets, MATCH_DAY)
if not errors:
    entered = Counter(area_of_ticket[code] for code in {e["ticket_id"] for e in events})
    errors = check_camera(camera, area_of_exit, entered, MATCH_DAY)
if errors:
    raise SystemExit(f"Chưa gửi, có {len(errors)} lỗi. Ví dụ: {errors[:5]}")

# 3. Gửi thử
trial = call("POST", "validate", {"tickets": ticket_rows, "events": event_rows, "camera": camera_rows})
valid, ignored = all(v is True for v in find(trial, "valid")), [c for cols in find(trial, "ignored_columns") for c in cols]
print(f"Gửi thử: valid = {valid}, cột bị bỏ qua: {ignored or 'không có'}")
if not valid or ignored:
    raise SystemExit(f"Chưa đạt: {json.dumps(trial, ensure_ascii=False)[:1500]}")
if not REAL:
    raise SystemExit(0)

# 4. Gửi thật: cả danh sách vé, rồi sự kiện và camera, mỗi lần tối đa 10.000 dòng
call("PUT", "tickets", {"rows": ticket_rows})
for path, rows in {"events": event_rows, "camera": camera_rows}.items():
    for i in range(0, len(rows), 10_000):
        reply = call("POST", path, {"rows": rows[i:i + 10_000]})
        if reply["errors"]:  # engine vẫn ghi các dòng đúng và trả mã 200, nên phải tự xem
            raise SystemExit(f"Engine không nhận {len(reply['errors'])} chỗ ở {path}. Ví dụ: {reply['errors'][:5]}")
status = call("GET", "status")

# 5. So số người của mình với số engine đếm
ours, net = Counter(area_of_ticket.values()), net_by_area(camera, area_of_exit)
theirs = {row["area"]: row for rows in status.values() if isinstance(rows, list)
          for row in rows if isinstance(row, dict) and {"area", "tickets", "entered", "camera"} <= row.keys()}
if theirs.keys() != ours.keys():
    raise SystemExit(f"Đã gửi, nhưng chưa đọc được số từng khu trong /status: {json.dumps(status, ensure_ascii=False)[:800]}")
unknown = sum(find(status, "entered_without_ticket"))
print(f"Vào sân không có vé: {unknown}")
must_fix = [x for found in find(status, "must_fix") for x in found]
print(f"Chỗ engine báo phải sửa: {must_fix or 'không có'}")
ok = unknown == 0 and not must_fix
for area, row in theirs.items():
    same = (row["tickets"], row["entered"]) == (ours[area], entered[area])
    ok &= same
    print(f"Khu {area}: engine {row['tickets']} vé, {row['entered']} đã vào | mình {ours[area]} vé, {entered[area]} đã vào | {'KHỚP' if same else 'LỆCH'}")
for area, row in theirs.items():
    counted = row["camera"] or 0
    gap = (counted - row["entered"]) / row["entered"] if row["entered"] else 1
    same = counted == net[area] and abs(gap) <= TOLERANCE
    ok &= same
    print(f"Camera khu {area}: engine {counted} | mình {net[area]} | lệch {gap:+.1%} so với đã vào | {'KHỚP' if same else 'LỆCH'}")
print("ĐẠT" if ok else "CHƯA ĐẠT")
raise SystemExit(not ok)

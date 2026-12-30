"""Tạo bảng areas (khu) và seats (ghế) từ mat_bang/mat-bang.json, mặt bằng 3.717 ghế Quang khóa ngày 30/12/2026.

Đọc từ file chứ không chép số ghế vào code: mặt bằng có bản quyền, không đưa lên Git."""
import json
from pathlib import Path

from kho import open_store, write

AREAS = [(1, "A", "standard"), (2, "VIP", "vip"), (3, "B", "standard")]
EXPECTED = {"A": 1560, "VIP": 951, "B": 1206}  # tổng Quang ghi trong tài liệu
file = Path(__file__).parents[2] / "mat_bang" / "mat-bang.json"

area_id = {name: i for i, name, _ in AREAS}
found = sorted(json.loads(file.read_text(encoding="utf-8"))["seats"], key=lambda s: (s["block"], s["row"], s["seat_number"]))
seats = [{"seat_id": n, "area_id": area_id[s["area"]], "seat_class": s["seat_class"], "block": s["block"], "row": s["row"],
          "seat_number": s["seat_number"]} for n, s in enumerate(found, 1)]

# Kiểm tra trước khi ghi, vì Iceberg không tự chặn
places = {(s["block"], s["row"], s["seat_number"]) for s in seats}
assert len(places) == len(seats), "Có ghế bị trùng"
for i, name, seat_class in AREAS:
    mine = [s for s in seats if s["area_id"] == i]
    assert len(mine) == EXPECTED[name], f"Khu {name}: có {len(mine)} ghế, cần {EXPECTED[name]}"
    assert {s["seat_class"] for s in mine} == {seat_class}, f"Khu {name}: có ghế sai hạng"

store = open_store()
areas = [{"area_id": i, "name": n, "seat_class": c} for i, n, c in AREAS]
for table, rows in {"areas": areas, "seats": seats}.items():
    print(f"evac.{table}: đọc lại được {write(store, table, rows)} dòng")

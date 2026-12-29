"""Tạo bảng areas (khu) và seats (ghế)."""
from kho import open_store, write

AREAS = [(1, "A", "standard"), (2, "VIP", "vip"), (3, "B", "standard")]
# khối: (area_id, [(từ hàng, đến hàng, số ghế mỗi hàng), ...])
BLOCKS = {
    1: (1, [(1, 8, 13), (9, 22, 10)]),
    2: (1, [(1, 22, 25)]),
    3: (1, [(1, 22, 30)]),
    4: (2, [(1, 6, 23), (7, 13, 20), (14, 22, 23)]),
    5: (2, [(1, 6, 22), (7, 10, 19), (11, 13, 20), (14, 22, 22)]),
    6: (3, [(1, 2, 26), (3, 22, 30)]),
    7: (3, [(1, 2, 22), (3, 22, 26)]),
}
EXPECTED = {"A": 1454, "VIP": 951, "B": 1216}  # tổng Quang ghi trong file

seat_class = {area_id: cls for area_id, _, cls in AREAS}
seats = []
for block, (area_id, parts) in BLOCKS.items():
    for first, last, count in parts:
        for row in range(first, last + 1):
            for number in range(1, count + 1):
                seats.append({"seat_id": len(seats) + 1, "area_id": area_id, "seat_class": seat_class[area_id],
                              "block": block, "row": row, "seat_number": number})

# Kiểm tra trước khi ghi, vì Iceberg không tự chặn
places = {(s["block"], s["row"], s["seat_number"]) for s in seats}
assert len(places) == len(seats), "Có ghế bị trùng"
for area_id, name, _ in AREAS:
    found = sum(s["area_id"] == area_id for s in seats)
    assert found == EXPECTED[name], f"Khu {name}: có {found} ghế, cần {EXPECTED[name]}"

store = open_store()
areas = [{"area_id": i, "name": n, "seat_class": c} for i, n, c in AREAS]
for table, rows in {"areas": areas, "seats": seats}.items():
    print(f"evac.{table}: đọc lại được {write(store, table, rows)} dòng")

"""Tạo bảng khu và ghe."""
import pyarrow as pa
from kho import mo_kho

KHU = [(1, "A", "thuong"), (2, "VIP", "vip"), (3, "B", "thuong")]
# khối: (khu_id, [(từ hàng, đến hàng, số ghế mỗi hàng), ...])
KHOI = {
    1: (1, [(1, 8, 13), (9, 22, 10)]),
    2: (1, [(1, 22, 25)]),
    3: (1, [(1, 22, 30)]),
    4: (2, [(1, 6, 23), (7, 13, 20), (14, 22, 23)]),
    5: (2, [(1, 6, 22), (7, 10, 19), (11, 13, 20), (14, 22, 22)]),
    6: (3, [(1, 2, 26), (3, 22, 30)]),
    7: (3, [(1, 2, 22), (3, 22, 26)]),
}
DUNG = {"A": 1454, "VIP": 951, "B": 1216}  # tổng Quang ghi trong file

hang_ve = {khu_id: hv for khu_id, _, hv in KHU}
ghe = []
for khoi, (khu_id, cac_doan) in KHOI.items():
    for tu, den, so_luong in cac_doan:
        for hang in range(tu, den + 1):
            for so in range(1, so_luong + 1):
                ghe.append({"ghe_id": len(ghe) + 1, "khu_id": khu_id, "hang_ve": hang_ve[khu_id],
                            "khoi": khoi, "hang": hang, "so_ghe": so})

# Kiểm tra trước khi ghi, vì Iceberg không tự chặn
vi_tri = {(g["khoi"], g["hang"], g["so_ghe"]) for g in ghe}
assert len(vi_tri) == len(ghe), "Có ghế bị trùng"
for khu_id, ten, _ in KHU:
    dem = sum(g["khu_id"] == khu_id for g in ghe)
    assert dem == DUNG[ten], f"Khu {ten}: có {dem} ghế, cần {DUNG[ten]}"

kho = mo_kho()
khu = pa.Table.from_pylist([{"khu_id": i, "ten": t, "hang_ve": h} for i, t, h in KHU])
for ten, du_lieu in {"khu": khu, "ghe": pa.Table.from_pylist(ghe)}.items():
    bang = kho.create_table_if_not_exists(f"evac.{ten}", schema=du_lieu.schema)
    bang.overwrite(du_lieu)
    so_dong = kho.load_table(f"evac.{ten}").scan().to_arrow().num_rows  # đọc lại từ kho
    print(f"evac.{ten}: đọc lại được {so_dong} dòng, bảng có {len(bang.history())} phiên bản")
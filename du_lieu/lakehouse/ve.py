"""Tạo khách và vé giả lập cho 3.621 ghế, kiểm tra rồi ghi vào lakehouse."""
import random
from collections import Counter

import pyarrow as pa
from kho import mo_kho
from kiem_tra import kiem_ve

random.seed(2026)  # chạy lại vẫn ra đúng các vé này
# Tỉ lệ nhóm tuổi: Chin và cộng sự, trang 12, đếm ở một sân Canada. Cùng số với engine của Quang.
TRE_EM, NGUOI_TRE, NGUOI_GIA = 0.06, 0.29, 0.12  # còn lại là người lớn
DI_KEM = 0.01  # người cần người đi cùng: Maulik và cộng sự 2011, tỉ lệ trong dân số

kho = mo_kho()
ghe = kho.load_table("evac.ghe").scan().to_arrow().to_pylist()
ghe.sort(key=lambda g: g["ghe_id"])
theo_cho = {(g["khoi"], g["hang"], g["so_ghe"]): g["ghe_id"] for g in ghe}

# 1. Trẻ em và người cần đi kèm ngồi cạnh một người lớn
so_di_kem = round(len(ghe) * DI_KEM)
con_lai = len(ghe) - so_di_kem
nguoi, cap = {}, {}  # ghe_id -> (nhóm tuổi, hỗ trợ); ghe_id -> ghế người đi cùng
cho = ghe[:]
random.shuffle(cho)
can_kem = [("nguoi_lon", "di_kem")] * so_di_kem + [("tre_em", "")] * round(con_lai * TRE_EM)
for g in cho:
    if not can_kem:
        break
    canh = theo_cho.get((g["khoi"], g["hang"], g["so_ghe"] + 1))
    if g["ghe_id"] in nguoi or canh is None or canh in nguoi:
        continue
    nguoi[g["ghe_id"]], nguoi[canh] = can_kem.pop(0), ("nguoi_lon", "")
    cap[g["ghe_id"]] = canh
assert not can_kem, "Không đủ ghế cạnh nhau"

# 2. Các ghế còn lại
nhom = ["nguoi_tre"] * round(con_lai * NGUOI_TRE) + ["nguoi_gia"] * round(con_lai * NGUOI_GIA)
trong = [g["ghe_id"] for g in cho if g["ghe_id"] not in nguoi]
nhom += ["nguoi_lon"] * (len(trong) - len(nhom))
nguoi |= {ghe_id: (tuoi, "") for ghe_id, tuoi in zip(trong, nhom)}

# 3. Thành hai bảng khach và ve
ma = lambda ghe_id: f"V{ghe_id:05}"
khach = [{"khach_id": g["ghe_id"], "ho_tro": nguoi[g["ghe_id"]][1]} for g in ghe]
ve = [{"ma_ve": ma(g["ghe_id"]), "ghe_id": g["ghe_id"], "khach_id": g["ghe_id"], "hang_ve": g["hang_ve"],
       "loai_ve": nguoi[g["ghe_id"]][0], "ma_ve_di_kem": ma(cap[g["ghe_id"]]) if g["ghe_id"] in cap else None,
       "trang_thai": "ban"} for g in ghe]

loi = kiem_ve(ve, ghe)
if loi:
    raise SystemExit(f"Không ghi gì, có {len(loi)} lỗi. Ví dụ: {loi[:5]}")

for ten, dong in {"khach": khach, "ve": ve}.items():
    du_lieu = pa.Table.from_pylist(dong)
    bang = kho.create_table_if_not_exists(f"evac.{ten}", schema=du_lieu.schema)
    bang.overwrite(du_lieu)
    print(f"evac.{ten}: đọc lại được {kho.load_table(f'evac.{ten}').scan().to_arrow().num_rows} dòng")
print("Nhóm tuổi:", dict(Counter(v["loai_ve"] for v in ve)))
print("Cần người đi cùng:", so_di_kem, "| Số cặp:", len(cap))
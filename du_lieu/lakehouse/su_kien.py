"""Tạo sự kiện giả lập cho từng vé: quét vé, quét mặt, vào ghế, rời ghế. Kiểm tra rồi ghi vào lakehouse."""
import random
from collections import Counter
from datetime import datetime, timedelta, timezone

import pyarrow as pa
from kho import mo_kho
from kiem_su_kien import VN, kiem_su_kien

random.seed(2026)
NGAY = "2026-12-31"  # ngày diễn ra trận, phải trùng ngày lúc mở đợt nhận bên engine
# Các số dưới đây đều là GIẢ ĐỊNH, chưa có nguồn. Bóng lăn lúc 19:00.
MO_CONG, DONG_NHAT, HET_VAO = 90, 30, -10  # số phút trước giờ bóng lăn
DEN_SAN = 0.95   # tỉ lệ khách có vé và tới sân
RA_NGOAI = 0.08  # tỉ lệ khách rời ghế trong trận
QUAY_LAI = 0.70  # trong số đó, bao nhiêu người đã quay lại
bong_lan = datetime.fromisoformat(f"{NGAY}T19:00:00").replace(tzinfo=VN)

kho = mo_kho()
doc = lambda ten: kho.load_table(f"evac.{ten}").scan().to_arrow().to_pylist()
ve = sorted(doc("ve"), key=lambda v: v["ma_ve"])
dang_ban = [v for v in ve if v["trang_thai"] == "ban"]

# 1. Hai người đi cùng thì tới cùng lúc, cùng cổng
nhom, da_xep = [], set()
for v in sorted(dang_ban, key=lambda v: v["ma_ve_di_kem"] is None):  # các cặp trước
    if v["ma_ve"] not in da_xep:
        cung = [v["ma_ve"]] + ([v["ma_ve_di_kem"]] if v["ma_ve_di_kem"] else [])
        nhom.append(cung)
        da_xep.update(cung)

# 2. Mỗi nhóm một chuỗi sự kiện
su_kien = []
for cung in nhom:
    if random.random() > DEN_SAN:
        continue
    cong = f"C{random.randint(1, 4)}"
    quet = bong_lan - timedelta(minutes=random.triangular(HET_VAO, MO_CONG, DONG_NHAT))
    ngoi = quet + timedelta(minutes=random.uniform(3, 12))
    chuoi = [("quet_ve", quet, cong), ("quet_mat", quet + timedelta(seconds=random.randint(5, 20)), cong), ("vao_ghe", ngoi, None)]
    if random.random() < RA_NGOAI:
        ra = bong_lan + timedelta(minutes=random.uniform(25, 40))
        chuoi.append(("roi_ghe", ra, None))
        if random.random() < QUAY_LAI:
            chuoi.append(("vao_ghe", ra + timedelta(minutes=random.uniform(3, 10)), None))
    for ma in cung:
        su_kien += [{"ma_ve": ma, "loai": loai, "thoi_gian": gio.replace(microsecond=0).astimezone(timezone.utc), "diem": diem}
                    for loai, gio, diem in chuoi]

loi = kiem_su_kien(su_kien, ve, NGAY)
if loi:
    raise SystemExit(f"Không ghi gì, có {len(loi)} lỗi. Ví dụ: {loi[:5]}")

du_lieu = pa.Table.from_pylist(su_kien)
bang = kho.create_table_if_not_exists("evac.su_kien", schema=du_lieu.schema)
bang.overwrite(du_lieu)
print(f"evac.su_kien: đọc lại được {kho.load_table('evac.su_kien').scan().to_arrow().num_rows} dòng")
print("Theo loại:", dict(Counter(s["loai"] for s in su_kien)))

# 3. Số của mình, để so với engine sau khi gửi
ten_khu = {k["khu_id"]: k["ten"] for k in doc("khu")}
khu_cua_ghe = {g["ghe_id"]: ten_khu[g["khu_id"]] for g in doc("ghe")}
khu_cua_ve = {v["ma_ve"]: khu_cua_ghe[v["ghe_id"]] for v in dang_ban}
da_vao = Counter(khu_cua_ve[ma] for ma in {s["ma_ve"] for s in su_kien})
for khu, so_ve in Counter(khu_cua_ve.values()).items():
    print(f"Khu {khu}: {so_ve} vé, {da_vao[khu]} đã vào")
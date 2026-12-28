"""Các luật kiểm tra sự kiện. Engine không báo các lỗi này nên phải tự bắt trước khi ghi.
Chạy riêng file này để thử: mỗi chuỗi sự kiện cố tình làm sai phải bị bắt."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone

VN = timezone(timedelta(hours=7))
LOAI = ("quet_ve", "quet_mat", "vao_ghe", "roi_ghe")


def kiem_su_kien(su_kien, ve, ngay):
    """Trả về danh sách (mã vé, lý do). Danh sách trống là đạt. ngay: ngày diễn ra trận, dạng 2026-12-31."""
    dau = datetime.fromisoformat(ngay).replace(tzinfo=VN)
    cuoi = dau + timedelta(days=2)  # engine nhận tới hết ngày hôm sau
    dang_ban = {v["ma_ve"] for v in ve if v["trang_thai"] == "ban"}
    loi, theo_ve = [], defaultdict(list)
    for s in su_kien:
        ma, gio = s["ma_ve"], s["thoi_gian"]
        if ma not in dang_ban:
            loi.append((ma, "vé không có hoặc đã hủy"))
        elif s["loai"] not in LOAI:
            loi.append((ma, f"sai loại sự kiện: {s['loai']}"))
        elif gio.tzinfo is None:
            loi.append((ma, "giờ thiếu múi giờ"))
        elif not dau <= gio < cuoi:
            loi.append((ma, "giờ nằm ngoài trận"))
        else:
            theo_ve[ma].append(s)
    for ma, chuoi in theo_ve.items():
        da_quet = dang_ngoi = False
        for s in sorted(chuoi, key=lambda s: (s["thoi_gian"], LOAI.index(s["loai"]))):
            loai = s["loai"]
            if loai == "quet_ve":
                if da_quet:
                    loi.append((ma, "quét vé hai lần"))
                da_quet = True
            elif not da_quet:
                loi.append((ma, f"{loai} khi chưa quét vé"))
            elif loai == "vao_ghe":
                if dang_ngoi:
                    loi.append((ma, "vào ghế hai lần liền"))
                dang_ngoi = True
            elif loai == "roi_ghe":
                if not dang_ngoi:
                    loi.append((ma, "rời ghế khi chưa vào ghế"))
                dang_ngoi = False
    return loi


if __name__ == "__main__":
    ngay = "2026-12-31"
    ve = [{"ma_ve": "V1", "trang_thai": "ban"}, {"ma_ve": "V2", "trang_thai": "huy"}]

    def chuoi(*viec, ma="V1"):  # viec: "18:00 quet_ve"
        return [{"ma_ve": ma, "loai": v.split()[1], "thoi_gian": datetime.fromisoformat(f"{ngay}T{v.split()[0]}:00+07:00")} for v in viec]

    dung = chuoi("18:00 quet_ve", "18:01 quet_mat", "18:10 vao_ghe", "19:30 roi_ghe", "19:40 vao_ghe")
    ca_thu = {
        "vé không có hoặc đã hủy": chuoi("18:00 quet_ve", ma="V2"),
        "sai loại sự kiện": chuoi("18:00 qua_cong"),
        "giờ thiếu múi giờ": [s | {"thoi_gian": s["thoi_gian"].replace(tzinfo=None)} for s in chuoi("18:00 quet_ve")],
        "giờ nằm ngoài trận": [s | {"thoi_gian": s["thoi_gian"] + timedelta(days=5)} for s in chuoi("18:00 quet_ve")],
        "quét vé hai lần": chuoi("18:00 quet_ve", "18:05 quet_ve"),
        "vao_ghe khi chưa quét vé": chuoi("18:00 vao_ghe", "18:05 quet_ve"),
        "vào ghế hai lần liền": chuoi("18:00 quet_ve", "18:05 vao_ghe", "18:06 vao_ghe"),
        "rời ghế khi chưa vào ghế": chuoi("18:00 quet_ve", "18:05 roi_ghe"),
    }
    truot = 0
    for ten, sai in ca_thu.items():
        dat = any(ten in ly_do for _, ly_do in kiem_su_kien(sai, ve, ngay))
        truot += not dat
        print("ĐẠT " if dat else "TRƯỢT", "bắt được:", ten)
    dat = kiem_su_kien(dung, ve, ngay) == []
    truot += not dat
    print("ĐẠT " if dat else "TRƯỢT", "cho qua: chuỗi đúng, rời ghế rồi quay lại")
    raise SystemExit(bool(truot))
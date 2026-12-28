"""Các luật kiểm tra vé. Iceberg không tự chặn dữ liệu sai nên phải chạy trước khi ghi vào kho."""
from collections import Counter

LOAI_VE = {"tre_em", "nguoi_tre", "nguoi_lon", "nguoi_gia"}


def kiem_ve(ve, ghe):
    """Trả về danh sách (mã vé, lý do). Danh sách trống là đạt."""
    ghe = {g["ghe_id"]: g for g in ghe}
    theo_ma = {v["ma_ve"]: v for v in ve}
    dang_ban = [v for v in ve if v["trang_thai"] == "ban"]
    so_ma = Counter(v["ma_ve"] for v in ve)
    so_ghe = Counter(v["ghe_id"] for v in dang_ban)
    so_khach = Counter(v["khach_id"] for v in dang_ban)
    loi = []
    for v in ve:
        ma, cho = v["ma_ve"], ghe.get(v["ghe_id"])
        if so_ma[ma] > 1:
            loi.append((ma, "trùng mã vé"))
        if v["loai_ve"] not in LOAI_VE:
            loi.append((ma, f"sai nhóm tuổi: {v['loai_ve']}"))
        if v["trang_thai"] not in ("ban", "huy"):
            loi.append((ma, f"sai trạng thái: {v['trang_thai']}"))
        if cho is None:
            loi.append((ma, "ghế không tồn tại"))
        elif v["hang_ve"] != cho["hang_ve"]:
            loi.append((ma, f"vé {v['hang_ve']} nhưng ghế {cho['hang_ve']}"))
        if v["trang_thai"] == "ban" and so_ghe[v["ghe_id"]] > 1:
            loi.append((ma, "hai vé một ghế"))
        if v["trang_thai"] == "ban" and so_khach[v["khach_id"]] > 1:
            loi.append((ma, "một khách hai vé"))
        kem = v["ma_ve_di_kem"]
        if kem and (kem == ma or kem not in theo_ma):
            loi.append((ma, "vé đi kèm không hợp lệ"))
    return loi


if __name__ == "__main__":
    ghe = [{"ghe_id": 1, "hang_ve": "thuong"}, {"ghe_id": 2, "hang_ve": "thuong"}, {"ghe_id": 3, "hang_ve": "vip"}]
    dung = {"ma_ve": "V1", "ghe_id": 1, "khach_id": 1, "hang_ve": "thuong", "loai_ve": "nguoi_lon",
            "ma_ve_di_kem": None, "trang_thai": "ban"}
    ve_2 = dung | {"ma_ve": "V2", "ghe_id": 2, "khach_id": 2}
    ca_thu = {
        "hai vé một ghế": ve_2 | {"ghe_id": 1},
        "trùng mã vé": ve_2 | {"ma_ve": "V1"},
        "một khách hai vé": ve_2 | {"khach_id": 1},
        "vé thuong nhưng ghế vip": ve_2 | {"ghe_id": 3},
        "sai nhóm tuổi": ve_2 | {"loai_ve": "em_be"},
        "sai trạng thái": ve_2 | {"trang_thai": "xong"},
        "ghế không tồn tại": ve_2 | {"ghe_id": 99},
        "vé đi kèm không hợp lệ": ve_2 | {"ma_ve_di_kem": "V9"},
    }
    truot = 0
    for ten, sai in ca_thu.items():
        dat = any(ten in ly_do for _, ly_do in kiem_ve([dung, sai], ghe))
        truot += not dat
        print("ĐẠT " if dat else "TRƯỢT", "bắt được:", ten)
    for ten, on in {"hai vé đúng": ve_2, "ghế của vé đã hủy được bán lại": ve_2 | {"ghe_id": 1}}.items():
        dau = dung | {"trang_thai": "huy"} if "hủy" in ten else dung
        dat = kiem_ve([dau, on], ghe) == []
        truot += not dat
        print("ĐẠT " if dat else "TRƯỢT", "cho qua:", ten)
    raise SystemExit(bool(truot))
"""Gửi dữ liệu khách từ database có các bảng khu, ghe, khach, ve, su_kien sang máy mô phỏng.

    uv run python -m scripts.send_tables --may http://127.0.0.1:8001 --dot <mã đợt> --nap-ghe   nạp khu và ghế chuẩn, chỉ khi hai bảng còn trống
    uv run python -m scripts.send_tables --may http://127.0.0.1:8001 --dot <mã đợt> --thu       gửi thử, không ghi gì
    uv run python -m scripts.send_tables --may http://127.0.0.1:8001 --dot <mã đợt>             gửi thật
    uv run python -m scripts.send_tables --may http://127.0.0.1:8001 --dot <mã đợt> --lap 10    cứ 10 giây gửi một lần

Biến môi trường: KHACH_DATABASE_URL là database của các bảng trên, EVAC_KHOA_GHI là khóa ghi của đợt.
Gửi lại không tính thêm. Đổi ghế, hủy vé thì sửa hoặc xóa dòng trong bảng ve rồi gửi lại.
"""
import argparse
import os
import time
from datetime import datetime

import httpx
from sqlalchemy import create_engine, text

TICKETS = text("""SELECT v.ma_ve, k.ten AS khu, g.khoi, g.hang, g.so_ghe, v.loai_ve, v.hang_ve, h.ho_tro, v.ma_ve_di_kem
FROM ve v JOIN ghe g ON g.ghe_id = v.ghe_id JOIN khu k ON k.khu_id = g.khu_id JOIN khach h ON h.khach_id = v.khach_id ORDER BY v.ma_ve""")
EVENTS = text("SELECT su_kien_id, ma_ve, loai, thoi_gian, diem FROM su_kien WHERE su_kien_id > :after ORDER BY su_kien_id")
BATCH = 10_000
AGAIN = 500  # gửi lại chừng này sự kiện cuối, vì sự kiện ghi cùng lúc có thể hiện ra không đúng thứ tự số


def rows(database, query, **values) -> list[dict]:
    with database.connect() as c:
        return [{k: v.isoformat() if isinstance(v, datetime) else v for k, v in r.items()} for r in c.execute(query, values).mappings()]


def answer(r) -> dict:
    if r.status_code not in (200, 422):
        raise SystemExit(f"Máy mô phỏng trả lỗi {r.status_code}: {r.text[:300]}")
    return r.json()


def load_seats(c, database) -> str:
    """Nạp khu và ghế chuẩn vào hai bảng còn trống."""
    plan = answer(c.get("mat-bang"))
    with database.begin() as d:
        if d.scalar(text("SELECT COUNT(*) FROM khu")) or d.scalar(text("SELECT COUNT(*) FROM ghe")):
            raise SystemExit("Bảng khu hoặc ghe đã có dữ liệu nên không nạp. Hãy xem lại hai bảng đó trước.")
        number = {k["ten"]: n for n, k in enumerate(plan["khu"], 1)}
        d.execute(text("INSERT INTO khu (khu_id, ten, hang_ve) VALUES (:id, :ten, :hang_ve)"), [{"id": number[k["ten"]], "ten": k["ten"], "hang_ve": k["hang_ve"]} for k in plan["khu"]])
        d.execute(text("INSERT INTO ghe (ghe_id, khu_id, hang_ve, khoi, hang, so_ghe) VALUES (:id, :khu_id, :hang_ve, :khoi, :hang, :so_ghe)"),
                  [g | {"id": n, "khu_id": number[g["khu"]]} for n, g in enumerate(plan["ghe"], 1)])
    return f"Đã nạp {len(plan['khu'])} khu, {len(plan['ghe'])} ghế"


def send(c, database, after: int = 0) -> tuple[list[tuple[str, dict]], int]:
    """Gửi cả danh sách vé và các sự kiện sau số after. Trả về ([(bảng, câu trả lời)] của từng lượt gửi, số sự kiện cuối)."""
    tickets, events = rows(database, TICKETS), rows(database, EVENTS, after=max(0, after - AGAIN))
    last = max((e.pop("su_kien_id") for e in events), default=after)
    got = [("vé", answer(c.put("ve", json={"dong": tickets})))] if tickets else []
    return got + [("sự kiện", answer(c.post("su-kien", json={"dong": events[i:i + BATCH]}))) for i in range(0, len(events), BATCH)], last


def trial(c, database) -> dict:
    tickets, events = rows(database, TICKETS), rows(database, EVENTS, after=0)
    if not tickets and not events:
        raise SystemExit("Hai bảng ve và su_kien đang trống nên chưa có gì để gửi thử")
    for e in events:
        del e["su_kien_id"]
    return answer(c.post("kiem-tra", json={"ve": tickets, "su_kien": events}))


def tell(got: dict, name: str) -> None:
    print(f"{name}: nhận {got['nhan']} dòng, mới {got.get('moi', 0)}, sửa {got.get('sua', 0)}, đã có {got.get('trung', 0)}, hủy {got.get('huy', 0)}, lỗi {len(got['loi'])}")
    for e in got["loi"][:20]:
        print(f"  dòng {e['dong']}, cột {e['cot']}: {e['ly_do']}")
    if got["cot_bo_qua"]:
        print(f"  cột không dùng: {', '.join(got['cot_bo_qua'])}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--may", default="http://127.0.0.1:8001")
    p.add_argument("--dot", required=True)
    p.add_argument("--nap-ghe", action="store_true")
    p.add_argument("--thu", action="store_true")
    p.add_argument("--lap", type=float, default=0)
    a = p.parse_args()
    url = os.environ["KHACH_DATABASE_URL"]
    if not url.startswith("sqlite"):
        url = "postgresql+psycopg://" + url.partition("://")[2]
    database, after = create_engine(url), 0
    with httpx.Client(base_url=f"{a.may}/api/v1/dot-nhan/{a.dot}/", timeout=120, headers={"X-API-Key": os.environ["EVAC_KHOA_GHI"]}) as c:
        if a.nap_ghe:
            return print(load_seats(c, database))
        if a.thu:
            found = trial(c, database)
            for name in ("ve", "su_kien"):
                if found[name]:
                    tell(found[name], name)
            return print("Gửi thử đạt" if found["dat"] else "Gửi thử chưa đạt", found["sau_khi_nhan"]["can_sua"][:20] or "")
        while True:
            got, after = send(c, database, after)
            for name, one in got:
                tell(one, name)
            now = answer(c.get("tinh-trang"))
            print("; ".join(f"khu {k['khu']}: {k['ve']} vé, {k['da_vao']} đã vào, {k['o_ghe']} ở ghế" for k in now["theo_khu"]))
            if not a.lap:
                return
            time.sleep(a.lap)


if __name__ == "__main__":
    main()

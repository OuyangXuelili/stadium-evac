"""Gửi dữ liệu khách từ database có các bảng areas, seats, customers, tickets, events sang máy mô phỏng.

    uv run python -m scripts.send_tables --may http://127.0.0.1:8001 --dot <mã đợt> --nap-ghe   nạp khu và ghế chuẩn, chỉ khi hai bảng còn trống
    uv run python -m scripts.send_tables --may http://127.0.0.1:8001 --dot <mã đợt> --thu       gửi thử, không ghi gì
    uv run python -m scripts.send_tables --may http://127.0.0.1:8001 --dot <mã đợt>             gửi thật
    uv run python -m scripts.send_tables --may http://127.0.0.1:8001 --dot <mã đợt> --lap 10    cứ 10 giây gửi một lần

Biến môi trường: KHACH_DATABASE_URL là database của các bảng trên, EVAC_KHOA_GHI là khóa ghi của đợt.
Gửi lại không tính thêm. Đổi ghế, hủy vé thì sửa hoặc xóa dòng trong bảng tickets rồi gửi lại.
"""
import argparse
import os
import time
from datetime import datetime

import httpx
from sqlalchemy import create_engine, text

TICKETS = text("""SELECT t.ticket_id, a.name AS area, s.block, s."row", s.seat_number, t.age_group, t.seat_class, c.support, t.companion_ticket_id
FROM tickets t JOIN seats s ON s.seat_id = t.seat_id JOIN areas a ON a.area_id = s.area_id JOIN customers c ON c.customer_id = t.customer_id ORDER BY t.ticket_id""")
EVENTS = text("SELECT event_id, ticket_id, event_type, occurred_at, location FROM events WHERE event_id > :after ORDER BY event_id")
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
    plan = answer(c.get("seat-map"))
    with database.begin() as d:
        if d.scalar(text("SELECT COUNT(*) FROM areas")) or d.scalar(text("SELECT COUNT(*) FROM seats")):
            raise SystemExit("Bảng areas hoặc seats đã có dữ liệu nên không nạp. Hãy xem lại hai bảng đó trước.")
        number = {a["name"]: n for n, a in enumerate(plan["areas"], 1)}
        d.execute(text("INSERT INTO areas (area_id, name, seat_class) VALUES (:id, :name, :seat_class)"), [{"id": number[a["name"]], "name": a["name"], "seat_class": a["seat_class"]} for a in plan["areas"]])
        d.execute(text("INSERT INTO seats (seat_id, area_id, seat_class, block, \"row\", seat_number) VALUES (:id, :area_id, :seat_class, :block, :row, :seat_number)"),
                  [s | {"id": n, "area_id": number[s["area"]]} for n, s in enumerate(plan["seats"], 1)])
    return f"Đã nạp {len(plan['areas'])} khu, {len(plan['seats'])} ghế"


def send(c, database, after: int = 0) -> tuple[list[tuple[str, dict]], int]:
    """Gửi cả danh sách vé và các sự kiện sau số after. Trả về ([(bảng, câu trả lời)] của từng lượt gửi, số sự kiện cuối)."""
    tickets, events = rows(database, TICKETS), rows(database, EVENTS, after=max(0, after - AGAIN))
    last = max((e.pop("event_id") for e in events), default=after)
    got = [("vé", answer(c.put("tickets", json={"rows": tickets})))] if tickets else []
    return got + [("sự kiện", answer(c.post("events", json={"rows": events[i:i + BATCH]}))) for i in range(0, len(events), BATCH)], last


def trial(c, database) -> dict:
    tickets, events = rows(database, TICKETS), rows(database, EVENTS, after=0)
    if not tickets and not events:
        raise SystemExit("Hai bảng tickets và events đang trống nên chưa có gì để gửi thử")
    for e in events:
        del e["event_id"]
    return answer(c.post("validate", json={"tickets": tickets, "events": events}))


def tell(got: dict, name: str) -> None:
    print(f"{name}: nhận {got['received']} dòng, mới {got.get('new', 0)}, sửa {got.get('updated', 0)}, đã có {got.get('duplicate', 0)}, hủy {got.get('cancelled', 0)}, lỗi {len(got['errors'])}")
    for e in got["errors"][:20]:
        print(f"  dòng {e['line']}, cột {e['column']}: {e['reason']}")
    if got["ignored_columns"]:
        print(f"  cột không dùng: {', '.join(got['ignored_columns'])}")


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
    with httpx.Client(base_url=f"{a.may}/api/v1/intakes/{a.dot}/", timeout=120, headers={"X-API-Key": os.environ["EVAC_KHOA_GHI"]}) as c:
        if a.nap_ghe:
            return print(load_seats(c, database))
        if a.thu:
            found = trial(c, database)
            for name in ("tickets", "events"):
                if found[name]:
                    tell(found[name], name)
            return print("Gửi thử đạt" if found["valid"] else "Gửi thử chưa đạt", found["status_after"]["must_fix"][:20] or "")
        while True:
            got, after = send(c, database, after)
            for name, one in got:
                tell(one, name)
            now = answer(c.get("status"))
            print("; ".join(f"khu {k['area']}: {k['tickets']} vé, {k['entered']} đã vào, {k['in_seat']} ở ghế" for k in now["by_area"]))
            if not a.lap:
                return
            time.sleep(a.lap)


if __name__ == "__main__":
    main()

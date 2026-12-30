"""Soạn sẵn dữ liệu cho buổi demo cả khán đài: mở một trận giả lập, gửi vé, quét cổng, camera qua API, chốt số rồi xếp lượt chạy.

    uv run python -m scripts.demo                      gửi số và xếp 10 lượt cho mỗi tình huống
    uv run python -m scripts.demo --luot 0             chỉ gửi số, chưa chạy gì
    uv run python -m scripts.demo --chan A-2 --khu A   chọn lối bị chặn và khu có vật rơi, không thì lệnh tự chọn

Web và worker.py phải đang mở. Lệnh ngồi chờ và tự xếp thêm lượt cho tình huống nào chưa đủ để kết luận, xong hết mới thoát.
Mỗi lượt cả khán đài mất nhiều phút, nên chạy trước buổi demo một đêm.
Vé, lượt quét và số camera ở đây do lệnh này sinh ra, không phải của trận thật nào; tên trận luôn có chữ "giả lập".
Dùng tài khoản kỹ sư: tên đọc từ EVAC_USER, mật khẩu từ EVAC_PASSWORD, chưa đặt thì lệnh sẽ hỏi.
"""
import argparse
import os
import time
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from getpass import getpass
from random import Random

import httpx

from .match import answer, enter

NAME = "Trận giả lập"
KINDS = ("adult", "adult", "adult", "young", "older")
BATCH = 1000
WORDS = {"ok": "Đạt", "noted": "Đạt, có việc cần xem lại", "done": "Đã chạy, khu chưa có mốc để so", "over": "Không đạt, có lượt vượt mốc",
         "stuck": "Không đạt, còn người không tự ra được", "failed": "Chưa đủ kết quả, có lượt lỗi"}
AT = 30  # giây sau hiệu lệnh, đúng mức web đặt sẵn khi thêm chỗ vật rơi


def code_of(seat: dict, plan: dict) -> str:
    """Mã khu của ghế. Khu bán nhiều hạng vé thì tên khu trên vé là mã khu kèm hạng, ví dụ "A Vàng"."""
    return max((d["area"] for d in plan["exits"] if f"{seat['area']} ".startswith(f"{d['area']} ")), key=len)


def rows(plan: dict, day: str, share: float, rng: Random) -> dict[str, list[dict]]:
    """Mỗi khu bán chừng ấy phần ghế, 1% người có vé không tới, camera đếm hụt chưa tới 1%."""
    start = datetime.fromisoformat(f"{day}T18:00:00").replace(tzinfo=timezone(timedelta(hours=7)))
    tickets, events, inside = [], [], Counter()
    for i, seat in enumerate(plan["seats"]):
        if rng.random() > share:
            continue
        key = f"GL{i:05d}"
        tickets.append({"ticket_id": key} | {k: seat[k] for k in ("area", "block", "row", "seat_number")} | {"age_group": rng.choice(KINDS)})
        if rng.random() < 0.01:
            continue
        came = start + timedelta(minutes=rng.randint(0, 50))
        events += [{"ticket_id": key, "event_type": kind, "occurred_at": (came + timedelta(minutes=late)).isoformat()} for kind, late in (("ticket_scan", 0), ("seat_enter", 12))]
        inside[code_of(seat, plan)] += 1
    cameras = []
    for area, people in inside.items():
        doors = [d["exit_id"] for d in plan["exits"] if d["area"] == area]
        seen = round(people * (1 - rng.uniform(0.002, 0.008)))
        cameras += [{"exit_id": d, "start_time": start.isoformat(), "end_time": (start + timedelta(minutes=70)).isoformat(), "count_in": seen // len(doors) + (i < seen % len(doors)), "count_out": 0}
                    for i, d in enumerate(doors)]
    return {"tickets": tickets, "events": events, "camera": cameras}


def pick(plan: dict, area: str | None, shut: str | None) -> tuple[str, str]:
    """Khu và lối để thử khi người dùng không nêu: khu nhiều lối nhất, lối thứ hai của khu đó."""
    doors = {}
    for d in plan["exits"]:
        doors.setdefault(d["area"], []).append(d["exit_id"])
    area = area or max(doors, key=lambda k: len(doors[k]))
    return area, shut or f"{area}-{str(sorted(doors[area])[min(1, len(doors[area]) - 1)]).removeprefix(area + '-')}"


def finish(c, keys: set[str], wait: float = 30):
    """Chờ tới khi tình huống nào cũng có kết luận. Thiếu lượt thì xếp thêm đúng số máy chủ đòi."""
    while True:
        found = [o for o in answer(c.get("product/tier/options")) if o["id"] in keys]
        for o in found:
            if o["verdict"]["state"] in ("few", "unsure"):
                answer(c.post(f"options/{o['id']}/extend", json={}))
                print(f"Thêm lượt cho {o['name']}, vì {len(o['runs'])} lượt chưa đủ để kết luận")
                break
        else:
            if not any(o["verdict"]["state"] == "running" for o in found):
                return found
        time.sleep(wait)


def base(c, area: str, head: str) -> None:
    """Màn Báo vật rơi tính hướng đèn từ một lượt mở mọi lối của riêng khu đó, nên khu này phải có sẵn một lượt."""
    stand = {"x-stand": next(a["id"] for a in answer(c.get("product/tier"))["areas"] if a["facts"]["place"]["code"] == area)}
    version = answer(c.get("product", headers=stand))["version_id"]
    made = answer(c.post(f"stand-versions/{version}/scenarios", headers=stand,
                         json={"name": f"Mở mọi lối ra, {NAME.lower()}", "headcount_id": head, "narrowed": []}))
    answer(c.post(f"scenarios/{made['id']}/runs", headers=stand, json={"mode": "nearest", "repeats": 1}))
    print(f"Đã xếp 1 lượt cho khu {area}, để màn Báo vật rơi có chỗ tính hướng đèn", flush=True)


def main():
    p = argparse.ArgumentParser(description="Soạn sẵn dữ liệu cho buổi demo cả khán đài")
    p.add_argument("--may", default="http://127.0.0.1:8001")
    p.add_argument("--ngay", default=date.today().isoformat())
    p.add_argument("--day", type=float, default=0.9, help="phần ghế đã bán, 0.9 là 90%%")
    p.add_argument("--luot", type=int, default=10, help="số lượt mỗi tình huống, 0 là chưa chạy")
    p.add_argument("--chan", help="lối bị chặn, dạng khu-lối, ví dụ A-2; bỏ trống thì lấy lối thứ hai của khu nhiều lối nhất")
    p.add_argument("--khu", help="khu có vật rơi; bỏ trống thì lấy khu nhiều lối nhất")
    p.add_argument("--loi-bac", type=int, default=1, help="lối bậc có vật rơi")
    a = p.parse_args()
    with httpx.Client(base_url=a.may + "/api/v1/", timeout=300) as c:
        enter(c, os.getenv("EVAC_USER") or input("Tài khoản kỹ sư: "), os.getenv("EVAC_PASSWORD") or getpass("Mật khẩu: "))
        match = answer(c.post("intakes", json={"name": NAME, "match_date": a.ngay}))
        home, key = f"intakes/{match['id']}", {"X-API-Key": match["write_key"]}
        plan = answer(c.get(f"{home}/seat-map", headers=key))
        a.khu, a.chan = pick(plan, a.khu, a.chan)
        for path, all_rows in rows(plan, a.ngay, a.day, Random(2026)).items():
            # danh sách vé luôn gửi cả một lần, hai loại kia gửi từng phần
            size = len(all_rows) if path == "tickets" else BATCH
            for i in range(0, len(all_rows), size):
                answer(c.request("PUT" if path == "tickets" else "POST", f"{home}/{path}", json={"rows": all_rows[i:i + size]}, headers=key))
            print(f"Đã gửi {path}: {len(all_rows)} dòng")
        heads = {h["area"]: h for h in answer(c.post(f"{home}/headcounts", json={"name": NAME}))["headcounts"]}
        print("Đã chốt:", ", ".join(f"khu {k} {h['total']} người" for k, h in heads.items()))
        if not a.luot:
            return
        ask = {"headcounts": {k: h["id"] for k, h in heads.items()}, "repeats": a.luot, "share": 1}
        # ba hàng ở giữa lối bậc, đúng chỗ web đặt khi bấm nút thêm
        middle = -(-len({s["row"] for s in plan["seats"] if code_of(s, plan) == a.khu}) // 2)
        rock = {"where": a.khu, "incident": {"aisle": a.loi_bac, "row_from": middle - 1, "row_to": middle + 1, "at": AT}}
        base(c, a.khu, heads[a.khu]["id"])
        made = set()
        for name, more in (("Mở mọi lối", {}), (f"Chặn lối {a.chan}", {"shut": [a.chan]}),
                           (f"Vật rơi ở khu {a.khu}", rock), (f"Vật rơi ở khu {a.khu}, có LED", rock | {"led": True})):
            o = answer(c.post("product/tier/options", json=ask | more | {"name": f"{name}, {NAME.lower()}"}))
            made.add(o["id"])
            print(f"Đã xếp {a.luot} lượt: {o['name']}, {o['people']} người", flush=True)
        for o in finish(c, made):
            print(f"{o['name']}: {WORDS.get(o['verdict']['state'], o['verdict']['state'])}, sau {len(o['runs'])} lượt")


if __name__ == "__main__":
    main()

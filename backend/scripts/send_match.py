"""Giả lập một trận: gửi vé, quét cổng, camera và sự kiện ở ghế qua API theo đúng thứ tự giờ, in số người thay đổi.

    uv run python -m scripts.send_match [--may http://127.0.0.1:8001] [--buoc 10] [--cho 0.5]

--buoc: mỗi lần gửi gom bao nhiêu phút của trận. --cho: nghỉ bao nhiêu giây giữa hai lần gửi.
Dữ liệu là bộ mẫu tự đặt trong audience/headcount.py, không phải khán giả thật. Lượt nào cũng gửi lại một phần dữ liệu của
lượt trước, như máy quét mất mạng gửi lại. Tài khoản kỹ sư đọc từ biến môi trường EVAC_USER và EVAC_PASSWORD.
Máy quét và camera thật chỉ cần gửi đúng dạng này, kèm khóa của nguồn ở tiêu đề X-Device-Key.
"""
import argparse
import csv
import io
import os
import time

import httpx

KINDS = ("tickets", "gate", "camera", "events")
NUMBERS = ("block", "row", "seat_number", "count_in", "count_out")


def minutes(clock: str) -> int:
    return int(clock[:2]) * 60 + int(clock[3:])


def play(c, name: str, step: int = 10, wait: float = 0, say=print) -> tuple[dict, dict]:
    """c: phiên đã đăng nhập. Trả về (tình trạng cuối, lần chốt)."""
    data = {k: [{c: int(v) if c in NUMBERS else v for c, v in r.items()} for r in
                csv.DictReader(io.StringIO(c.get(f"headcounts/sample/{k}.csv").raise_for_status().content.decode("utf-8-sig")))]
            for k in KINDS}
    feed = c.post("feeds", json={"name": name}).raise_for_status().json()
    url, repeated = f"feeds/{feed['id']}", 0

    def send(kind, rows):
        nonlocal repeated
        if rows:
            r = c.post(f"{url}/{kind}", json={"rows": rows}, headers={"X-Device-Key": feed["keys"][kind]}).raise_for_status().json()
            repeated += r["duplicate"]

    send("tickets", data["tickets"])
    timed = sorted(((minutes(r["time"]), k, r) for k in KINDS[1:] for r in data[k]), key=lambda x: x[0])
    before = {}
    for start in range(timed[0][0] // step * step, timed[-1][0] + 1, step):
        for kind in KINDS[1:]:
            now = [r for at, k, r in timed if k == kind and start <= at < start + step]
            send(kind, before.get(kind, [])[-5:] + now)
            before[kind] = now
        s = c.get(url).raise_for_status().json()
        say(f"{s['latest']}  đã vào {s['inside']}/{s['sold']}  ở ghế {s['seated']}  rời ghế {s['left']}  camera {s['camera']}")
        time.sleep(wait)
    head = c.post(f"{url}/headcounts", json={"name": name}).raise_for_status().json()
    c.post(f"{url}/close").raise_for_status()
    say(f"Chốt {head['total']} người, nguồn {head['chosen']}. {repeated} dòng gửi lặp, không tính thêm.")
    return s, head


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--may", default="http://127.0.0.1:8001")
    p.add_argument("--ten", default="Trận giả lập qua API")
    p.add_argument("--buoc", type=int, default=10)
    p.add_argument("--cho", type=float, default=0.5)
    a = p.parse_args()
    with httpx.Client(base_url=a.may + "/api/v1/", timeout=60) as c:
        c.post("auth/login", headers={"x-csrf-token": "login"},
               json={"email": os.environ["EVAC_USER"], "password": os.environ["EVAC_PASSWORD"]}).raise_for_status()
        c.headers["x-csrf-token"] = c.get("auth/me").json()["csrf"]
        play(c, a.ten, a.buoc, a.cho)


if __name__ == "__main__":
    main()

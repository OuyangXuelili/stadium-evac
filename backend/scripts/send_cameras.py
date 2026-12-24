"""Giả lập camera: gửi số người đã ra ở từng lối lên web, để thử chế độ trực tiếp.

    uv run python -m scripts.send_cameras <mã kịch bản> [--nhanh 10] [--cham 3=0.6] [--may http://127.0.0.1:8001]

Số gửi đi lấy từ camera giả lập của lượt chạy đầu tiên. --cham 3=0.6 cho lối 3 ra chậm còn 60%, để xem
web có báo lệch không. Tài khoản đọc từ biến môi trường EVAC_USER và EVAC_PASSWORD. Camera thực tế chỉ cần gửi đúng dạng này.
"""
import argparse
import os
import time

import httpx


def main():
    p = argparse.ArgumentParser()
    p.add_argument("scenario")
    p.add_argument("--nhanh", type=float, default=10)
    p.add_argument("--cham", action="append", default=[])
    p.add_argument("--may", default="http://127.0.0.1:8001")
    a = p.parse_args()
    slow = {d: float(v) for d, v in (x.split("=") for x in a.cham)}
    with httpx.Client(base_url=a.may + "/api/v1/", timeout=30) as c:
        c.post("auth/login", headers={"x-csrf-token": "login"},
               json={"email": os.environ["EVAC_USER"], "password": os.environ["EVAC_PASSWORD"]}).raise_for_status()
        c.headers["x-csrf-token"] = c.get("auth/me").json()["csrf"]
        runs = [r for o in c.get(f"scenarios/{a.scenario}/comparison").json() for r in o["runs"]
                if (r["summary"] or {}).get("cameras")]
        seen, step = runs[0]["summary"]["cameras"]["seen"], runs[0]["summary"]["cameras"]["step"]
        for i in range(len(next(iter(seen.values())))):
            out = {d: xs[int(i * slow.get(d, 1))] for d, xs in seen.items()}
            c.post(f"scenarios/{a.scenario}/live", json={"at": (i + 1) * step, "out": out}).raise_for_status()
            print(f"giây {(i + 1) * step:.0f}: {out}", flush=True)
            time.sleep(step / a.nhanh)


if __name__ == "__main__":
    main()

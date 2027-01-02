"""Hỏi đáp bằng lời ngay trong cửa sổ lệnh, qua API đang mở.

    uv run python -m scripts.question "KB-02 có đạt không?"          hỏi một câu
    uv run python -m scripts.question                                 hỏi nhiều câu, bỏ trống rồi Enter là thoát

API phải mở với khóa của mô hình, xem README mục Hỏi đáp bằng lời. Tài khoản đọc từ EVAC_USER và EVAC_PASSWORD,
chưa đặt thì lệnh sẽ hỏi. Nhiều khu thì chọn khu bằng --khu, bỏ trống là khu mặc định.
"""
import argparse
import os
import sys
from getpass import getpass

import httpx

from .match import answer, enter


def talk(c, question: str, before: list[dict], say=print) -> str:
    found = answer(c.post("questions", json={"question": question, "before": before[-6:]}))
    say(found["answer"])
    for w in found["warnings"]:
        say(f"  lưu ý: {w}")
    say(f"  nguồn: {'; '.join(dict.fromkeys(s['about'] for s in found['sources'] if s['about'] != 'chưa có')) or 'không tra số nào'}")
    return found["answer"]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("cau", nargs="?", help="câu hỏi, bỏ trống thì hỏi nhiều câu")
    p.add_argument("--may", default="http://127.0.0.1:8001")
    p.add_argument("--khu", help="tên khu khán đài")
    a = p.parse_args()
    with httpx.Client(base_url=a.may + "/api/v1/", timeout=600) as c:
        try:
            c.get("auth/me")
        except httpx.ConnectError:
            raise SystemExit(f"Chưa gọi được API ở {a.may}. Hãy mở run.cmd trước") from None
        enter(c, os.environ.get("EVAC_USER") or input("Tài khoản: "), os.environ.get("EVAC_PASSWORD") or getpass("Mật khẩu: "))
        if a.khu:
            stands = {s["name"]: s["id"] for s in answer(c.get("product"))["stands"]}
            if a.khu not in stands:
                raise SystemExit(f"Không có khu “{a.khu}”. Các khu: {', '.join(stands)}")
            c.headers["x-stand"] = stands[a.khu]
        if not (ready := answer(c.get("questions")))["on"]:
            raise SystemExit(f"Phần hỏi đáp chưa bật: {ready['why']}")
        if a.cau:
            return talk(c, a.cau, [])
        before = []
        while question := input("\nHỏi: ").strip():
            before.append({"question": question, "answer": talk(c, question, before)})


if __name__ == "__main__":
    main()

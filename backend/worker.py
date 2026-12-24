"""Tiến trình chạy mô phỏng, tách khỏi web: python worker.py [--luot 2] [--het-thi-tat]

Tắt web, tiến trình này vẫn chạy tiếp. Tắt chính nó thì lượt đang dở quay lại hàng đợi, lần mở sau chạy lại cùng seed."""
import argparse
import logging
import sys

from db import migrate
from services.queue import Runner

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ask = argparse.ArgumentParser(description="Chạy các lượt mô phỏng trong hàng đợi")
    ask.add_argument("--luot", type=int, help="số lượt chạy cùng lúc, mặc định theo số nhân máy")
    ask.add_argument("--het-thi-tat", action="store_true", help="hết lượt chờ thì tự tắt")
    args = ask.parse_args()
    migrate()
    logging.basicConfig(level=logging.WARNING)
    runner = Runner(args.luot)
    print(f"Đang chờ việc, chạy {runner.slots} lượt cùng lúc. Đóng cửa sổ này để dừng.", flush=True)
    try:
        runner.loop(args.het_thi_tat)
    except KeyboardInterrupt:
        print("Đang dừng. Lượt dở sẽ chạy lại lần sau.")
    finally:
        runner.stop()

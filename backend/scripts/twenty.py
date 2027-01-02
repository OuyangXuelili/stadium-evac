"""Hỏi mô hình thật 20 câu có đáp án, in từng câu trả lời và đúng bao nhiêu trên 20.

    uv run --env-file .env python -m scripts.twenty

Cần GEMINI_API_KEY trong backend/.env. Câu hỏi ở tests/test_talk_20.py, chạy trên khán đài và kết quả đặt sẵn trong thư mục tạm,
không đụng database thật. Mỗi lần gọi mô hình cách nhau ít nhất 5 giây để không vượt mức mỗi phút; đổi bằng EVAC_LLM_PACE."""
import os
import sys

import pytest

from agent.language_model import ModelError, chosen


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        model = chosen()
    except ModelError as e:
        raise SystemExit(f"Chưa chạy được: {e}") from None
    if not model:
        raise SystemExit("Chưa chạy được: chưa có GEMINI_API_KEY. Thêm dòng đó vào backend/.env rồi chạy lại đúng lệnh có --env-file .env")
    print(f"Mô hình: {model.name}. Đang hỏi 20 câu, mỗi câu gọi mô hình vài lần nên mất nhiều phút.", flush=True)
    os.environ["EVAC_LLM_CHECK"] = "1"
    return pytest.main(["-q", "-s", "--tb=line", "--no-header", "-W", "ignore", "tests/test_talk_20.py::test_real_model"])


if __name__ == "__main__":
    raise SystemExit(main())

"""Trang hỏi đáp trên web: chưa có khóa thì chỉ cách bật, có trả lời thì hiện đủ nguồn và lưu ý, lỗi thì hiện đúng lý do. Chữ người dùng gõ không thành mã HTML."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[2] / "frontend" / "scripts" / "ask.mjs"
pytestmark = pytest.mark.skipif(not shutil.which("node") or not (SCRIPT.parents[1] / "node_modules").is_dir(), reason="cần Node và thư viện của giao diện")

SAID = {"answer": "KB-01 đạt.\nTrung bình 413,6 giây.", "by_rule": False, "warnings": ["Khu A: có chỗ ùn"], "draft": None,
        "sources": [{"tool": "whole_result", "about": "KB-01, khán giả tự đi"}, {"tool": "result", "about": "chưa có"}, {"tool": "x", "about": "KB-01, khán giả tự đi"}]}


def page(turns=(), role="engineer", replies=(), earlier=(), off="Chưa có khóa của mô hình ngôn ngữ"):
    given = {"off": off, "turns": list(turns), "role": role, "replies": list(replies), "question": "Còn KB-02?", "earlier": list(earlier)}
    done = subprocess.run(["node", str(SCRIPT)], input=json.dumps(given).encode(), capture_output=True, timeout=120)
    assert not done.returncode, done.stderr.decode("utf-8", "replace")[-800:]
    return json.loads(done.stdout)


def test_page_states():
    draft = {"name": "Thử", "headcount_id": "x", "blocked": ["3"]}
    turns = [{"id": 1, "question": "<b>KB-01</b> có đạt không?", "answer": SAID}, {"id": 2, "question": "Tạo giúp", "answer": SAID | {"draft": draft, "by_rule": True, "sources": []}},
             {"id": 3, "question": "Hỏng", "error": "Mô hình báo đã hết số lượt hỏi của hôm nay"}, {"id": 4, "question": "Đang chờ"}]
    r = page(turns)
    assert "Chưa có khóa của mô hình ngôn ngữ." in r["off"] and "GEMINI_API_KEY=" in r["off"] and "run.cmd" in r["off"]
    html = r["turns"]
    assert "&lt;b&gt;KB-01&lt;/b&gt;" in html and "<b>" not in html
    assert "Trung bình 413,6 giây." in html and "Khu A: có chỗ ùn" in html and html.count("Nguồn: KB-01, khán giả tự đi.") == 1
    assert "Bản nháp, chưa lưu:" in html and "chặn lối 3" in html and "#/kich-ban/tao" in html and "Câu ghép sẵn" in html and "không dùng số liệu nào" in html
    assert "hết số lượt hỏi của hôm nay." in html and "Đang tra số liệu" in html
    assert "Hỏi lại" not in html and "Hỏi lại" in page([turns[2]])["turns"]  # chỉ câu cuối hỏi lại được
    assert "#/kich-ban/tao" not in page(turns, role="viewer")["turns"]


def test_question_carries_earlier_answers_and_shows_the_reason():
    earlier = [{"id": i, "question": f"Câu {i}", "answer": SAID} for i in range(8)] + [{"id": 9, "question": "Hỏng", "error": "x"}]
    r = page(replies=[{"status": 200, "body": SAID}, {"status": 409, "body": {"detail": "Mô hình đang quá tải"}}, {"status": 502, "body": {}}], earlier=earlier)
    assert r["sent"][0]["url"] == "/api/v1/questions" and r["sent"][0]["method"] == "POST" and r["sent"][0]["body"]["question"] == "Còn KB-02?"
    assert [b["question"] for b in r["sent"][0]["body"]["before"]] == [f"Câu {i}" for i in range(2, 8)] and r["sent"][0]["body"]["before"][0]["answer"] == SAID["answer"]
    assert r["got"] == [{"answer": SAID}, {"error": "Mô hình đang quá tải"}, {"error": "Máy chủ chưa sẵn sàng"}]

"""Agent tra loi bang loi: so bia thi khong toi nguoi dung, hai kieu noi mo hinh gui va doc dung dang, loi thi bao bang cau de hieu."""
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

from agent import ask, language_model, talk
from agent.language_model import Call, Model, ModelError, Turn
from agent.spoken import mistakes

from .test_api import client, engineer, login  # noqa: F401
from .test_ask import NEAREST, flow, option

GOOD = ask.result(flow(option("nearest", NEAREST)), "Kín ghế")
FEW = ask.result(flow(option("nearest", NEAREST[:3])), "Kín ghế")
PAIR = ask.compare(flow(option("nearest", NEAREST), option("plan", [t - 5 for t in NEAREST])), "Kín ghế")
NONE = ask.result(flow(option("nearest", NEAREST)), "Cháy 90 giây")


def world(*options):
    w = flow(*(options or [option("nearest", NEAREST)]))
    w.s = SimpleNamespace(commit=lambda: None)
    return w


class Script:
    """Mo hinh gia: tra lan luot cac tin da dat, ghi lai nhung gi no nhan duoc."""

    def __init__(self, *says):
        self.says, self.seen = list(says), []

    def reply(self, rules, turns, tools):
        self.seen.append(list(turns))
        said = self.says.pop(0) if len(self.says) > 1 else self.says[0]
        if isinstance(said, str):
            return Turn("model", said)
        return Turn("model", calls=[Call(f"c{i}", name, given) for i, (name, given) in enumerate(said)])


LOOK = [("result", {"scenario": "Kín ghế"})]


@pytest.mark.parametrize(("text", "results"), [
    ("Trung bình 110,1 giây, chậm nhất 120 giây, tính trên 10 lượt.", [GOOD]), ("Trung bình 110.1 giây.", [GOOD]),
    ("Kịch bản Kín ghế đạt, mốc là 300 giây.", [GOOD]), ("Chưa kết luận được là đạt hay không, mới có 3 lượt.", [FEW]),
    ("Không thể nói là an toàn. Kết quả là đạt.", [GOOD]), ("Theo phiếu nhanh hơn ở mọi cặp lượt, trung bình 5 giây.", [PAIR]),
    ("So với khán giả tự đi thì đi theo phiếu nhanh hơn 5 giây.", [PAIR]), ("Khán giả tự đi chậm hơn.", [PAIR]),
    ("Chưa có. Không có kịch bản tên “Cháy 90 giây”.", [NONE]), ("Bạn muốn hỏi kịch bản nào?", []),
    ("Sân có 1.454 ghế.", [{"about": "Khu A", "seats": 1454}]), ("Khu này có 2 lối ra: lối 1 và lối B5.", [{"about": "Khu A", "exits": ["1", "B5"]}])])
def test_true_words_pass(text, results):
    assert mistakes(text, results) == []


@pytest.mark.parametrize(("text", "results"), [
    ("Mất khoảng 90 giây.", [GOOD]), ("Mất 110 giây.", [GOOD]),
    ("Mất 2 phút.", [GOOD]), ("Có 120 người.", [GOOD]), ("Mất hai phút.", [GOOD]), ("Đạt 95%.", [GOOD]),  # 120 la giay, khong phai nguoi
    ("Kịch bản này không đạt.", [GOOD]), ("Kịch bản này đạt.", [FEW]), ("Phương án này an toàn.", [GOOD]),
    ("Đi theo phiếu nhanh hơn.", [GOOD]), ("Khán giả tự đi nhanh hơn theo phiếu.", [PAIR]), ("Theo phiếu chậm hơn.", [PAIR]),
    ("Ra hết sau 90 giây.", [NONE]), ("Kịch bản đó chạy rồi.", [NONE]), ("Khu này có 1.454 ghế.", []), ("", [GOOD]),
    ("Người dùng nên đi lối Z9.", [GOOD]), ("Đã tạo kịch bản cho bạn.", []), ("Seed 7 chậm nhất.", [GOOD]),
    ("Khu này có 3 lối ra.", [{"about": "Khu A", "exits": ["1", "2"]}]), ("Mất 2 giây.", [{"about": "Khu A", "exits": ["1", "2"]}])])
def test_made_up_words_are_caught(text, results):
    assert mistakes(text, results)


def test_absent_scenario_may_be_named_only_to_deny_it():
    lack = ask.missing("Không có kịch bản “KB-06”")
    for text in ("Không có kịch bản KB-06.", "Kịch bản KB-06 không tồn tại.", "Hiện chưa có KB-6."):
        assert mistakes(text, [lack], ["KB-06"]) == []
    for text in ("KB-06 mất 110 giây.", "Không có số liệu.", "Có 1 kịch bản. Không có gì thêm.", "Không có kịch bản KB-07."):
        assert mistakes(text, [lack, GOOD], ["KB-06"])


def test_things_asked_for_that_do_not_exist_may_be_named():
    """Hỏi một thứ không có thì phải nói được là không có nó, không rơi về câu ghép sẵn. Chưa tra danh sách thì không được nói là không có."""
    names = [{"about": "1 kịch bản của cả khán đài", "scenarios": [{"name": "KB-02, chặn lối A1"}]}]
    places = [{"about": "cả khán đài", "seats": 90, "areas": [{"name": "Khu A", "seats": 90, "exits": ["A1", "A2"]}]}]
    for answer, results, question in [("Không có kịch bản KB-2b.", names, "KB-2b có đạt không?"), ("Không có kịch bản KB-07.", names, "Kịch bản số 7 có đạt không?"),
                                      ("Không có kịch bản nào chặn lối A9.", names, "Chặn lối A9 thì sao?"), ("Khán đài không có lối ra A9, chỉ có A1 và A2.", places, "Lối A9 ở đâu?"),
                                      ("Không có khu C12.", places, "Khu C12 có mấy lối?"), ("Chưa có số liệu về hàng 99.", places, "Hàng 99 có mấy ghế?")]:
        assert mistakes(answer, results, question=question) == [], answer
    assert mistakes("Không có lối A9.", names, question="Lối A9 ở đâu?")  # chưa tra các lối ra
    assert mistakes("Không có lối A9.", places, question="Khán đài có mấy lối?")  # người dùng không hỏi lối này
    assert mistakes("Không có lối A9, lối A9 mất 90 ghế.", places, question="Lối A9 ở đâu?")


def test_condition_never_run_may_be_repeated_only_to_say_so():
    run = [{"about": "KB-01", "people": 180, "total_time": {"mean": "413,6 giây"}}]
    asked = "Nếu có 5000 khán giả thì KB-01 mất bao lâu?"
    assert mistakes("Hệ thống chưa chạy với điều kiện 5000 khán giả. KB-01 chạy với 180 người, mất trung bình 413,6 giây.", run, question=asked) == []
    assert mistakes("Chưa chạy với 5.000 khán giả.", run, question=asked) == []
    assert mistakes("Với 5000 khán giả thì mất 413,6 giây.", run, question=asked)
    assert mistakes("Chưa chạy với 5000 khán giả, ước chừng 900 giây.", run, question=asked)
    assert mistakes("Chưa chạy với 6000 khán giả.", run, question=asked)


def test_people_in_seats_come_only_from_the_event_file():
    head = {"about": "Trận", "people": 83, "sold": 87}
    bad_time = {"about": "chưa có", "why": "“25:99” không phải giờ:phút"}
    assert mistakes("Trận có 83 người ở ghế.", [head])
    assert mistakes("25:99 không phải giờ hợp lệ, bạn cho lại giờ nhé.", [head, bad_time]) == []
    assert mistakes("Lúc 20:20 có 75 người đang ở ghế.", [{"about": "Trận lúc 20:20", "in_seat": 75}]) == []


def test_answer_has_no_english_opening():
    assert mistakes("Based on the data, KB-01 đạt.", [{"about": "KB-01", "verdict": "đạt"}])


def test_existing_scenario_is_not_denied():
    lack = ask.missing("Kịch bản này chưa chạy cách khu cháy ra trước")
    for text in ("Không có kịch bản KB-05. Kịch bản này chưa chạy.", "Kịch bản KB-05 không tồn tại.", "Không tìm thấy kịch bản “KB-5”."):
        assert mistakes(text, [lack | {"name": "KB-05, cháy"}], [], ["KB-05"])
    for text in ("Kịch bản KB-05 chưa chạy cách khu cháy ra trước.", "KB-05 chưa có kết quả với cách đó."):
        assert mistakes(text, [lack | {"name": "KB-05, cháy"}], [], ["KB-05"]) == []


def test_areas_of_one_result_can_be_compared():
    area = lambda name, t: {"name": name, "last_out_seconds": {"mean": t}}  # noqa: E731
    r = {"about": "KB-02, khán giả tự đi", "verdict": "không đạt, có lượt vượt mốc", "areas": [area("Khu A (phía Nam)", 596.0), area("Khu B (phía Bắc)", 419.7)], "slowest_area": "Khu A (phía Nam)"}
    for text in ("Khu A ra chậm hơn khu B, trung bình 596,0 giây so với 419,7 giây.", "Khi khán giả tự đi, khu B ra sớm hơn khu A.", "Khu A ra chậm hơn."):
        assert mistakes(text, [r]) == [], text
    for text in ("Khu B ra chậm hơn khu A.", "Khu A ra sớm hơn khu B.", "Đi theo phiếu thì khu A ra sớm hơn.", "Khu A đi theo phiếu nhanh hơn tự đi.", "KB-02 chậm hơn."):
        assert mistakes(text, [r]), text
    assert mistakes("Khu A ra chậm hơn khu B.", [{k: v for k, v in r.items() if k != "slowest_area"}])


def test_undecided_is_not_the_same_as_not_faster():
    open_ = PAIR | {"conclusion": "chưa kết luận, có cặp nhanh hơn, có cặp chậm hơn"}
    for text in ("Đèn LED không nhanh hơn, vì chưa kết luận được.", "Theo phiếu không giúp mọi người ra sớm hơn."):
        assert mistakes(text, [open_])
    for text in ("Chưa kết luận được, vì có cặp nhanh hơn, có cặp chậm hơn.", "Chưa kết luận được là theo phiếu có nhanh hơn hay không."):
        assert mistakes(text, [open_]) == []
    assert mistakes("Khán giả tự đi không nhanh hơn theo phiếu.", [PAIR]) == []


def test_undecided_is_not_called_failed_and_no_field_names():
    assert mistakes("Kịch bản này chưa đạt hay chưa kết luận được.", [FEW]) and mistakes("Có verdict là đạt.", [GOOD])


def test_unknown_audience_lists_the_real_names():
    w = SimpleNamespace(headcounts=lambda: [{"id": "1", "name": "Trận 20/12"}])
    for r in (ask.audience(w, "Mới nhất"), ask.audience_at(w, "Mới nhất", "20:20")):
        assert r["about"] == "chưa có" and "“Mới nhất”" in r["why"] and "“Trận 20/12”" in r["why"]


def test_wrong_parameters_are_not_a_result():
    assert "gi" in talk.look_up(None, Call("a", "scenarios", {"gi": 1}))["error"] and "scenario" in talk.look_up(None, Call("a", "result", {}))["error"]


def test_refusing_without_looking_is_asked_once_more():
    m = Script("Tôi chỉ trả lời về khán đài.", LOOK, "Trung bình 110,1 giây.")
    assert talk.answer(world(), m, "Kín ghế mất bao lâu?")["answer"] == "Trung bình 110,1 giây."
    m = Script("Tôi chỉ trả lời về khán đài.")
    r = talk.answer(world(), m, "Thủ đô của Pháp là gì?")
    assert r["answer"] == "Tôi chỉ trả lời về khán đài." and len(m.seen) == 2 and not r["by_rule"]


def test_wrong_number_is_rewritten():
    m = Script(LOOK, "Mất 90 giây.", "Trung bình 110,1 giây.")
    r = talk.answer(world(), m, "Kín ghế mất bao lâu?")
    assert r["answer"] == "Trung bình 110,1 giây." and not r["by_rule"] and r["sources"][0]["about"] == "Kín ghế, khán giả tự đi"
    assert "90 giây" in m.seen[2][-1].text and m.seen[2][-1].who == "user"
    assert "evidence" not in m.seen[1][-1].results[0][2] and r["sources"][0]["evidence"]["option"] == "nearest"


def test_stubborn_model_never_reaches_the_user():
    r = talk.answer(world(), Script(LOOK, "Mất 90 giây."), "Kín ghế mất bao lâu?")
    assert r["by_rule"] and "90" not in r["answer"] and "110,1 giây" in r["answer"]
    r = talk.answer(world(), Script("Mất 90 giây."), "Kín ghế mất bao lâu?")
    assert r["by_rule"] and "Chưa có số liệu" in r["answer"] and not r["sources"]


def test_model_that_only_calls_tools_is_stopped():
    m = Script(LOOK)
    r = talk.answer(world(), m, "Kín ghế mất bao lâu?")
    assert len(m.seen) == talk.ROUNDS and r["by_rule"] and len(r["sources"]) == 1


def test_bad_calls_come_back_as_errors():
    m = Script([("xoa_het", {}), ("result", None), ("result", {"scenario": "Kín ghế", "mode": "theo phiếu"})], "Bạn hỏi về kịch bản nào?")
    r = talk.answer(world(), m, "?")
    assert all("error" in got for *_, got in m.seen[1][-1].results) and r["sources"] == []


def test_earlier_answers_are_not_a_source():
    m = Script("Vẫn là 110,1 giây.", LOOK, "Vẫn là 110,1 giây.")
    r = talk.answer(world(), m, "Nhắc lại giúp", [("Kín ghế mất bao lâu?", "110,1 giây")])
    assert [t.who for t in m.seen[0]] == ["user", "model", "user"] and len(m.seen) == 3 and r["sources"]


def test_scenario_number_is_enough_unless_two_share_it():
    items = [{"id": str(i), "name": n} for i, n in enumerate(["KB-01, cả khán đài, mở mọi lối", "KB-02, chặn lối 1", "KB-02, chặn lối 2", "KB-010, khác"])]
    assert ask.named(items, "kb-01")["id"] == "0" and ask.named(items, "KB-02, chặn lối 2")["id"] == "2"
    with pytest.raises(ask.Missing, match="nhiều kịch bản.*chặn lối 1.*chặn lối 2"):
        ask.named(items, "KB-02")
    for name in ("KB-03", "KB", "mở mọi lối", ""):
        with pytest.raises(ask.Missing, match="Không có kịch bản"):
            ask.named(items, name)


def test_exit_names_read_like_the_web():
    assert [ask.door(d) for d in ("A-3", "VIP-1", "2", "A-xe-lan-1", "xe-lan-2")] == ["A3", "VIP 1", "2", "Khoang xe lăn 1 khu A", "Khoang xe lăn 2"]
    assert ask.read_name("KB-02, cả khán đài, chặn lối A-3, VIP-1") == "KB-02, cả khán đài, chặn lối A3, VIP 1"


def test_every_tool_is_described():
    assert {t["name"] for t in talk.TOOLS} == set(ask.TOOLS) == set(talk.PLAIN)
    by = {t["name"]: t["parameters"] for t in talk.TOOLS}
    assert by["result"]["required"] == ["scenario"] and by["result"]["properties"]["mode"]["enum"] == ["nearest", "plan", "led"]
    assert by["whole_compare"]["properties"]["first"]["enum"] == list(ask.WAYS)
    assert by["draft"]["properties"]["blocked"]["type"] == "array"


# hai kieu noi, thu voi may chu gia tren may nay
@pytest.fixture
def server():
    got, replies = [], []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            got.append((self.path, dict(self.headers), json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            status, body = replies.pop(0)
            self.send_response(status)
            if status == 302:
                self.send_header("Location", "/khac")
            self.end_headers()
            self.wfile.write(body if isinstance(body, bytes) else json.dumps(body).encode())

        def log_message(self, *_):
            pass

    s = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield SimpleNamespace(url=f"http://127.0.0.1:{s.server_port}/v1", got=got, replies=replies)
    s.shutdown()
    s.server_close()


def test_chat_kind(server):
    first = {"role": "assistant", "content": None, "extra": "giữ nguyên", "tool_calls": [
        {"id": "a", "type": "function", "function": {"name": "result", "arguments": '{"scenario": "Kín ghế"}'}}]}
    server.replies += [(200, {"choices": [{"finish_reason": "tool_calls", "message": first}]}),
                       (200, {"choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": "Trung bình 110,1 giây."}}]})]
    r = talk.answer(world(), Model("m", "chat", server.url, "khoa"), "Kín ghế mất bao lâu?")
    assert r["answer"] == "Trung bình 110,1 giây."
    path, headers, body = server.got[1]
    assert path == "/v1/chat/completions" and headers["Authorization"] == "Bearer khoa" and body["model"] == "m"
    assert [m["role"] for m in body["messages"]] == ["system", "user", "assistant", "tool"] and body["messages"][2] == first
    assert body["messages"][3]["tool_call_id"] == "a" and json.loads(body["messages"][3]["content"])["total_seconds"]["mean"] == 110.1
    assert body["messages"][3]["name"] == "result"
    by = {t["function"]["name"]: t["function"] for t in body["tools"]}
    assert by["result"]["parameters"]["type"] == "object" and "parameters" not in by["scenarios"]


def test_claude_kind(server):
    first = [{"type": "thinking", "thinking": "", "signature": "x"}, {"type": "tool_use", "id": "a", "name": "result", "input": {"scenario": "Kín ghế"}}]
    server.replies += [(200, {"stop_reason": "tool_use", "content": first}),
                       (200, {"stop_reason": "end_turn", "content": [{"type": "text", "text": "Trung bình 110,1 giây."}]})]
    r = talk.answer(world(), Model("m", "claude", server.url, "khoa"), "Kín ghế mất bao lâu?")
    assert r["answer"] == "Trung bình 110,1 giây."
    path, headers, body = server.got[1]
    assert path == "/v1/messages" and {k.lower(): v for k, v in headers.items()}["x-api-key"] == "khoa"
    assert [m["role"] for m in body["messages"]] == ["user", "assistant", "user"] and body["messages"][1]["content"] == first
    assert body["messages"][2]["content"][0]["tool_use_id"] == "a" and body["system"] == talk.RULES
    assert body["tools"][0].keys() == {"name", "description", "input_schema"}


@pytest.mark.parametrize(("status", "body", "says"), [
    (401, {}, "Khóa"), (400, {"error": {"message": "API key not valid. khoa-bi-mat"}}, "Khóa"), (400, {}, "không nhận yêu cầu"),
    (429, {"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}, "hôm nay"), (418, {}, "lỗi 418"), (302, {}, "lỗi 302"), (200, b"<html>", "không đọc được"),
    (200, {"error": 1}, "không đúng dạng"), (200, {"choices": [{"finish_reason": "length", "message": {"content": "Mất"}}]}, "giữa chừng")])
def test_provider_errors_are_plain(server, status, body, says):
    server.replies.append((status, body))
    with pytest.raises(ModelError, match=says) as e:
        Model("m", "chat", server.url, "khoa-bi-mat").reply("", [Turn("user", "?")], [])
    assert "khoa-bi-mat" not in str(e.value) and len(server.got) == 1


@pytest.mark.parametrize(("status", "body", "wait"), [
    (429, {"error": {"details": [{"retryDelay": "0.05s"}]}}, 0.05), (503, {}, 2)])
def test_waits_then_asks_once_more(server, monkeypatch, status, body, wait):
    slept = []
    monkeypatch.setattr(language_model.time, "sleep", slept.append)
    server.replies += [(status, body), (200, {"choices": [{"finish_reason": "stop", "message": {"content": "Chào bạn"}}]})]
    m = Model("m", "chat", server.url)
    assert m.reply("", [Turn("user", "?")], []).text == "Chào bạn" and slept == [wait]
    server.replies += [(status, body)] * 2
    with pytest.raises(ModelError, match="hỏi quá nhanh|quá tải"):  # van ban thi thoi, khong goi mai
        m.reply("", [Turn("user", "?")], [])
    m.patience = 0.01
    server.replies += [(status, body)]
    with pytest.raises(ModelError):
        m.reply("", [Turn("user", "?")], [])
    assert len(server.got) == 5


def test_pace_between_calls(server, monkeypatch):
    slept = []
    monkeypatch.setattr(language_model.time, "sleep", slept.append)
    server.replies += [(200, {"choices": [{"message": {"content": "A"}}]})] * 2
    m = Model("m", "chat", server.url, pace=5)
    m.reply("", [], [])
    m.reply("", [], [])
    assert len(slept) == 1 and 4 < slept[0] <= 5


def clean(monkeypatch):
    for k in ("EVAC_LLM_MODEL", "EVAC_LLM_KIND", "EVAC_LLM_URL", "EVAC_LLM_KEY", "EVAC_LLM_WAIT", "GEMINI_API_KEY"):
        monkeypatch.delenv(k, raising=False)


def test_gemini_key_is_enough_and_goes_only_to_google(monkeypatch):
    clean(monkeypatch)
    monkeypatch.setenv("GEMINI_API_KEY", " khoa-bi-mat ")
    m = language_model.chosen()
    assert (m.name, m.kind, m.url, m.key) == (language_model.GEMINI_MODEL, "chat", language_model.GEMINI, "khoa-bi-mat") and "khoa-bi-mat" not in repr(m)
    monkeypatch.setenv("EVAC_LLM_MODEL", "khac")
    assert language_model.chosen().name == "khac" and language_model.chosen().key
    monkeypatch.setenv("EVAC_LLM_URL", "https://noi-khac.example/v1")
    assert language_model.chosen().key == ""
    monkeypatch.delenv("EVAC_LLM_URL")
    monkeypatch.setenv("EVAC_LLM_KIND", "claude")
    assert language_model.chosen().key == ""
    monkeypatch.delenv("EVAC_LLM_KIND")
    monkeypatch.setenv("GEMINI_API_KEY", "khoa bi mat")
    with pytest.raises(ModelError, match="chép lại") as e:
        language_model.chosen()
    assert "bi mat" not in str(e.value)


def test_settings(monkeypatch):
    clean(monkeypatch)
    assert language_model.chosen() is None
    monkeypatch.setenv("EVAC_LLM_MODEL", "m")
    with pytest.raises(ModelError, match="Thiếu EVAC_LLM_URL"):
        language_model.chosen()
    monkeypatch.setenv("EVAC_LLM_URL", "http://127.0.0.1:11434/v1/")
    assert language_model.chosen() == Model("m", "chat", "http://127.0.0.1:11434/v1", "", 60)
    monkeypatch.setenv("EVAC_LLM_URL", "http://xa.example/v1")
    monkeypatch.setenv("EVAC_LLM_KEY", "k")
    with pytest.raises(ModelError, match="https"):
        language_model.chosen()
    monkeypatch.delenv("EVAC_LLM_URL")
    monkeypatch.setenv("EVAC_LLM_KIND", "claude")
    assert language_model.chosen().url.startswith("https://")


def test_address(client, monkeypatch):  # noqa: F811
    for k in ("EVAC_LLM_MODEL", "GEMINI_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    assert client.get("questions").json()["on"] is False and "chưa có khóa" in client.post("questions", json={"question": "Có gì?"}).json()["detail"]
    monkeypatch.setattr(language_model, "chosen", lambda: Script("Bạn hỏi về kịch bản nào?"))
    login(client, "viewer")
    assert client.post("questions", json={"question": "Có gì?"}).json()["answer"] == "Bạn hỏi về kịch bản nào?"
    assert client.post("questions", json={"question": " "}).status_code == client.post("questions", json={"question": "a" * 501}).status_code == 422

    def broken():
        raise ModelError("Mô hình báo hết hạn mức")
    monkeypatch.setattr(language_model, "chosen", broken)
    r = client.post("questions", json={"question": "Có gì?"})
    assert r.json()["detail"] == "Mô hình báo hết hạn mức" and r.status_code == 409  # 502 tro len thi web giau mat ly do
    del client.headers["x-csrf-token"]
    assert client.post("questions", json={"question": "Có gì?"}).status_code == 403


def test_web_files_do_not_differ_only_by_case():
    """Windows coi Ask.tsx và ask.ts là một khi nạp "./ask", nên web không đóng gói được."""
    src = Path(__file__).parents[2] / "frontend" / "src"
    names = {}
    for p in [*src.rglob("*.ts"), *src.rglob("*.tsx")]:
        names.setdefault(str(p.with_suffix("")).lower(), []).append(p.name)
    assert not [n for n in names.values() if len(n) > 1]


def test_page_styles_are_its_own():
    """Mọi file kiểu dùng chung một trang web: trùng tên lớp gốc với App.css thì hai nơi làm hỏng nhau."""
    src = Path(__file__).parents[2] / "frontend" / "src"
    roots = lambda path: set(re.findall(r"^\.([\w-]+)", path.read_text("utf-8"), re.M))  # noqa: E731
    assert not roots(src / "features" / "ask" / "ask.css") & roots(src / "App.css")

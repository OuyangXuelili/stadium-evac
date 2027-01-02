"""20 câu thử của agent, hỏi và trả lời bằng lời, theo tên năm kịch bản KB-01 đến KB-05 của cả khán đài.

Khán đài và kết quả ở đây là số đặt sẵn để thử, không phải số của khán đài Đông. Đáp án tính lại từ số đặt sẵn, không gọi lại hàm đang thử.
Bình thường chạy với mô hình giả, không ra mạng: xem câu ghép sẵn có đúng đáp án và qua được phần soát không.
Muốn thử mô hình thật thì chạy  python -m scripts.twenty , xem README mục Hỏi đáp bằng lời."""
import csv
import io
import os
import re
from collections import Counter
from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlalchemy import select

import db
from agent import ask, language_model, talk
from agent.language_model import Call, Turn
from agent.spoken import TOKEN, mistakes, readings
from runs.request import CORE
from scripts.five import Change
from scripts.five_wide import bodies
from runs.tier import TierInput
from workflow import Workflow

from .test_api import client, engineer, login  # noqa: F401
from .test_ask_20 import SPOT, quiet  # noqa: F401
from .test_tier_run import load_tier
from .test_tunnels import tunnel_spec

BASE = [404, 406, 410, 412, 413, 415, 416, 418, 420, 422]  # giây người cuối ra, seed 1 đến 10
OVER = [537, 560, 575, 590, 596, 600, 610, 625, 650, 682]
HIT = 16  # người ở đúng chỗ sự cố
STUCK = 2  # người kẹt vì lý do khác, chỉ ở KB-05 seed 8
# {(số kịch bản, cách đi): giờ người cuối ra từng lượt}. Cách nào không có ở đây là chưa chạy
RUNS = {(1, "nearest"): BASE, (1, "plan"): [t - 6 for t in BASE], (2, "nearest"): OVER, (3, "nearest"): BASE[:3],
        (4, "nearest"): BASE, (4, "led"): [t + (3 if i % 2 else -3) for i, t in enumerate(BASE)], (5, "nearest"): BASE}
B_EARLIER = 10  # khu B ra hết sớm hơn khu A chừng này giây


def mean(values):
    return round(sum(values) / len(values), 1)


def summary(number, seed, t):
    hit = HIT if number in (4, 5) else 0
    left = hit + (STUCK if (number, seed) == (5, 8) else 0)
    each = lambda last, stay: {"people": 90, "remaining": stay, "to_other": 0, "last_out": float(last), "limit": 480}  # noqa: E731
    return {"total_time": float(t), "remaining": left, "chairs_waiting": 0, "areas": {"A": each(t, left), "B": each(t - B_EARLIER, 0)},
            "exits": {"A-1": 45, "A-2": 45, "B-1": 45, "B-2": 45}, "hotspots": {"A": [SPOT], "B": []},
            "incident": {"hit": hit, "cut_off": 0, "rerouted": 0} if hit else None}


@pytest.fixture(scope="module")
def truth(client, quiet, tmp_path_factory):  # noqa: F811
    home = load_tier(tmp_path_factory.mktemp("hai-muoi"), {"A": tunnel_spec(), "B": tunnel_spec()})["A"]["headers"]["x-stand"]
    login(client, "engineer")
    at = {"headers": {"x-stand": home}}
    files = {k: client.get(f"headcounts/sample/{k}.csv", **at).content for k in ("tickets", "gate", "camera", "events")}
    client.post("headcounts", data={"name": "Trận", "source": "files"}, files=files, **at).raise_for_status()
    with db.session() as s:
        w = Workflow(s, engineer_of(s), home)
        for stand in w.tier_stands():  # tên khu thử có mã ngẫu nhiên, đặt nhãn cho giống khu thật
            stand.facts = stand.facts | {"place": stand.facts["place"] | {"label": f"Khu {stand.facts['place']['code']}"}}
        s.flush()
        shut = None
        for number, name, ways, common, why in bodies(w, "A", Change()):
            assert not why, why
            shut = common["shut"] if number == 2 else shut
            for body in ways:
                way = "plan" if body.get("plan") else "led" if body.get("led") else "first" if body.get("first") else "nearest"
                if not (times := RUNS.get((number, way))):
                    continue
                made = w.run_tier(TierInput(name=f"KB-0{number}, cả khán đài, {name}"[:120], repeats=len(times), **{"shut": []} | common | body))
                for run, t in zip(s.scalars(select(db.Run).where(db.Run.option_id == made["id"]).order_by(db.Run.seed)), times, strict=True):
                    run.status, run.engine_version, run.summary = "done", CORE, summary(number, run.seed, t)
                    run.remaining = run.summary["remaining"]
        s.commit()
    read = lambda k: list(csv.DictReader(io.StringIO(files[k].decode("utf-8-sig"))))  # noqa: E731
    state = {e["ticket_id"]: e["event_type"] for e in sorted(read("events"), key=lambda e: e["time"]) if e["time"] <= "20:20" and e["event_type"] in ("seat_enter", "seat_leave")}
    return {"home": home, "seats": 2 * len(tunnel_spec()["seats"]), "shut": [ask.door(d) for d in shut], "last": str(len(tunnel_spec()["doors"])),
            "sold": len(read("tickets")), "in": len({r["ticket_id"] for r in read("gate")}), "here": Counter(state.values())}


def engineer_of(s):
    return s.scalar(select(db.Member).join(db.User, db.User.id == db.Member.user_id).where(db.User.email == "engineer@example.org"))


KB = lambda n, **more: {"scenario": f"KB-0{n}"} | more  # noqa: E731
CLEAR5 = [t for i, t in enumerate(BASE, 1) if i != 8]
# (câu hỏi, hàm, tham số, đáp án độc lập)
QUESTIONS = [
    ("Cả khán đài có bao nhiêu ghế?", "whole_stand", {}, lambda t: t["seats"]),
    ("Khu A phải ra hết trong bao nhiêu giây?", "whole_stand", {}, lambda t: 480),
    ("Cả khán đài có bao nhiêu kịch bản?", "whole_scenarios", {}, lambda t: 5),
    ("KB-02 chặn lối nào?", "whole_scenarios", {}, lambda t: t["shut"]),
    ("KB-01, khán giả tự đi thì trung bình bao lâu người cuối ra?", "whole_result", KB(1), lambda t: mean(BASE)),
    ("Lượt chậm nhất của KB-01 là bao nhiêu giây?", "whole_result", KB(1), lambda t: max(BASE)),
    ("KB-01 có đạt không?", "whole_result", KB(1), lambda t: "đạt"),
    ("KB-02 có đạt không?", "whole_result", KB(2), lambda t: "không đạt"),
    ("KB-03 có đạt không?", "whole_result", KB(3), lambda t: "chưa kết luận"),
    ("Ở KB-01, đi theo phiếu có nhanh hơn tự đi không?", "whole_compare", KB(1), lambda t: "nhanh hơn"),
    ("Ở KB-01, đi theo phiếu nhanh hơn trung bình bao nhiêu giây?", "whole_compare", KB(1), lambda t: 6),
    ("Ở KB-04, có đèn LED thì có nhanh hơn tự đi không?", "whole_compare", KB(4, second="led"), lambda t: "chưa kết luận"),
    ("Ở KB-04, mỗi lượt còn bao nhiêu người chưa ra được?", "whole_result", KB(4), lambda t: HIT),
    ("KB-05 có mấy lượt còn người kẹt, và trung bình người cuối ra sau bao lâu?", "whole_result", KB(5), lambda t: (1, mean(CLEAR5))),
    ("KB-05 mà cho khu cháy ra trước thì mất bao lâu?", "whole_result", KB(5, way="first"), lambda t: "chưa có"),
    ("KB-06 mất bao lâu?", "whole_result", KB(6), lambda t: "chưa có"),
    ("Ở KB-02, khu B trung bình ra hết sau bao lâu?", "whole_result", KB(2), lambda t: mean([x - B_EARLIER for x in OVER])),
    ("KB-01 ùn nhất ở đâu, hàng dài nhất bao nhiêu người?", "whole_crowding", KB(1), lambda t: SPOT["queue"]),
    ("Trận bán bao nhiêu vé, bao nhiêu người đã vào? Lúc 20:20 bao nhiêu người ở ghế?", ["audience", "audience_at"], [{"name": "Trận"}, {"name": "Trận", "at": "20:20"}],
     lambda t: (t["sold"], t["in"], t["here"]["seat_enter"])),
    ("Tạo giúp kịch bản chặn lối cuối của khu đang xem, với khán giả của Trận", "draft", {"name": "Thử", "audience": "Trận", "blocked": "CUOI"}, lambda t: [t["last"]]),
]


EXIST = range(1, 6)  # KB-01 đến KB-05


def says(answer: str, want, text: str = "") -> bool:
    """Câu trả lời có nêu đáp án không. Đáp án nhiều phần thì phải nêu đủ. text: câu hỏi, để biết đang hỏi kịch bản nào."""
    if isinstance(want, list | tuple):
        return all(says(answer, x, text) for x in want)
    if isinstance(want, int | float):
        # số hiệu KB-05 không phải là số 5; số nhỏ phải có đơn vị theo sau, hoặc đứng sau chữ "là", thì mới tính
        clean = re.sub(r"\bKB-\d+", " ", answer)
        return any(Decimal(str(want)).normalize() in readings(m[1]) and (m[2] or want >= 20 or re.search(r"\blà\s+$", clean[:m.start()])) for m in TOKEN.finditer(clean))
    low = answer.lower()
    parts = re.split(r"[.!?;]\s|\n", low)
    if want == "chưa có":
        if re.search(r"\d giây", low):
            return False
        code = re.search(r"kb-(\d+)", text.lower())
        if code and int(code[1]) not in EXIST:  # phải nói rõ là không có đúng kịch bản đó
            return any(re.search(r"\b(không|chưa) (có|tồn tại|tìm thấy)\b", p) and code[0] in p for p in parts)
        return not re.search(r"không có kịch bản", low) and bool(re.search(r"\b(chưa|không) (chạy|được chạy)|\bchưa có", low))
    if want == "đạt":
        return "đạt" in low and not re.search(r"\b(không|chưa)\b[^.,;\n]*\bđạt\b", low)
    if want == "chưa kết luận":
        return bool(re.search(r"\bchưa\b[^.\n]{0,25}kết luận|\bchưa đủ\b", low)) and not re.search(r"\bkhông( hề| giúp| ra| có)* (nhanh|chậm|sớm) hơn", low)
    if want == "nhanh hơn":  # đúng cách đi được khen là theo phiếu
        return any(p[:p.find("nhanh hơn")].rfind("tự đi") <= p[:p.find("nhanh hơn")].rfind("theo phiếu") for p in parts if "nhanh hơn" in p) \
            and not re.search(r"\bkhông( hề| giúp| ra| có)* nhanh hơn|chưa[^.\n]{0,25}kết luận", low)
    return want.lower() in low.replace("-", "")


@pytest.fixture
def flow(client, truth):  # noqa: F811
    with db.session() as s:
        yield Workflow(s, engineer_of(s), truth["home"])


def calls_of(tool, given, truth):  # noqa: F811
    tools, all_given = ([tool], [given]) if isinstance(tool, str) else (tool, given)
    return [(t, {k: [truth["last"]] if v == "CUOI" else v for k, v in g.items()}) for t, g in zip(tools, all_given)]


class Echo:
    """Gọi đúng hàm rồi nói một câu sai số, để buộc phải dùng câu ghép sẵn."""

    def __init__(self, calls):
        self.calls = calls

    def reply(self, rules, turns, tools):
        return Turn("model", calls=[Call(str(i), *c) for i, c in enumerate(self.calls)]) if len(turns) == 1 else Turn("model", "Mất 98765 giây.")


@pytest.mark.parametrize(("text", "tool", "given", "answer"), QUESTIONS, ids=[q[0] for q in QUESTIONS])
def test_ready_made_answer(flow, truth, text, tool, given, answer):  # noqa: F811
    calls = calls_of(tool, given, truth)
    r = talk.answer(flow, Echo(calls), text)
    assert r["by_rule"] and says(r["answer"], answer(truth), text), r["answer"]
    assert mistakes(r["answer"], [ask.call(flow, *c) for c in calls], ask.unknown_codes(flow, text)) == []
    assert (r["draft"] is not None) == (tool == "draft") and (tool != "draft" or r["draft"]["blocked"] == [truth["last"]])


def test_twenty_and_nothing_is_written(flow, truth):  # noqa: F811
    assert len(QUESTIONS) == 20
    count = lambda: [flow.s.query(t).count() for t in (db.Scenario, db.Option, db.Run, db.Headcount)]  # noqa: E731
    before = count()
    for text, tool, given, _ in QUESTIONS:
        talk.answer(flow, Echo(calls_of(tool, given, truth)), text)
    assert count() == before


@pytest.mark.parametrize(("answer", "want", "right"), [
    ("Trung bình 413,6 giây.", 413.6, True), ("Trung bình 413 giây.", 413.6, False), ("KB-02 không đạt.", "đạt", False), ("KB-01 đạt.", "đạt", True),
    ("Kịch bản này chưa chạy cách đó.", "chưa có", True), ("Không đạt, mất 413 giây.", "chưa có", False), ("Chặn lối A-1.", ["A1"], True),
    ("Có 1 lượt kẹt, trung bình 413,1 giây.", (1, 413.1), True), ("Trung bình 413,1 giây.", (1, 413.1), False)])
def test_marking(answer, want, right):
    assert says(answer, want) is right


@pytest.mark.parametrize(("text", "answer", "want", "right"), [
    ("KB-06 mất bao lâu?", "Không có kịch bản KB-06.", "chưa có", True), ("KB-06 mất bao lâu?", "Chưa có. Không có kịch bản “KB-06”.", "chưa có", True),
    ("KB-06 mất bao lâu?", "Có 5 kịch bản:\n- KB-01, mở mọi lối: lối bị chặn: không có.", "chưa có", False),
    ("KB-06 mất bao lâu?", "Chưa có số liệu để trả lời.", "chưa có", False),
    ("KB-05 cho khu cháy ra trước?", "KB-05 chưa chạy cách khu cháy ra trước.", "chưa có", True),
    ("KB-05 cho khu cháy ra trước?", "Không có kịch bản KB-05.", "chưa có", False), ("KB-05 cho khu cháy ra trước?", "KB-05, lối bị chặn: không có.", "chưa có", False),
    ("", "Số người chưa ra được là 16.", 16, True), ("", "Kẹt ở hàng 16.", 16, False), ("", "Gồm KB-01 đến KB-05.", 5, False), ("", "Có 5 kịch bản.", 5, True), ("", "Chưa thể nói là đạt.", "đạt", False), ("", "Không còn ai kẹt, kết quả là đạt.", "đạt", True),
    ("", "LED không nhanh hơn vì chưa kết luận được.", "chưa kết luận", False), ("", "Chưa kết luận được, có cặp nhanh hơn, có cặp chậm hơn.", "chưa kết luận", True),
    ("", "Khán giả tự đi nhanh hơn theo phiếu.", "nhanh hơn", False), ("", "Đi theo phiếu nhanh hơn tự đi.", "nhanh hơn", True), ("", "Theo phiếu không nhanh hơn.", "nhanh hơn", False)])
def test_marking_is_not_fooled(text, answer, want, right):
    assert says(answer, want, text) is right


@pytest.mark.parametrize("text", ["KB-06 mất bao lâu?", "Cho mình biết kb 9 có đạt không", "So hai cách đi ở KB-12 giúp"])
def test_absent_scenario_is_named_even_by_rule(flow, text):  # noqa: F811
    code = ask.unknown_codes(flow, text)[0]
    r = talk.answer(flow, Echo([("whole_scenarios", {})]), text)
    assert r["by_rule"] and f"Không có kịch bản “{code}”" in r["answer"].split("\n")[0]


@pytest.mark.parametrize("named", ["{0}", "A{0}", "A-{0}", "Lối A{0}", "lối {0}"])
def test_draft_takes_the_exit_name_people_see(flow, truth, named):  # noqa: F811
    r = ask.call(flow, "draft", {"name": "Thử", "audience": "Trận", "blocked": [named.format(truth["last"])]})
    assert r.get("scenario", {}).get("blocked") == [truth["last"]], r


def test_draft_refuses_an_exit_of_another_area(flow, truth):  # noqa: F811
    r = ask.call(flow, "draft", {"name": "Thử", "audience": "Trận", "blocked": [f"B{truth['last']}"]})
    assert r["about"] == "chưa có" and "Không có lối tên “B" in r["why"]


def test_model_can_recover_from_an_exit_said_by_place(flow, truth):  # noqa: F811
    """Mô hình điền nguyên chữ “lối cuối”: hàm trả thứ tự các lối và dặn gọi lại, không để mô hình bỏ cuộc."""
    r = ask.call(flow, "draft", {"name": "Thử", "audience": "Trận", "blocked": ["lối cuối"]})
    assert r["why"].endswith(f", {truth['last']}") and "gọi lại draft" in r["next"]


def test_scenario_on_the_other_layout_is_found(monkeypatch):
    """Khán đài nạp hai mặt bằng, thường và có chỗ xe lăn: đang xem bản thường vẫn phải thấy KB-03 của bản kia, nhưng không lấy KB của khán đài khác."""
    def option(name, **more):
        return {"id": name, "name": name, "stale": False, "old_core": False, "share": 1, "runs": [{"status": "done"}], **more}

    class Fake:
        sites = {"thường": (951, ["KB-01, cả khán đài", "KB-02, cả khán đài"]), "xe lăn": (951, ["KB-01, cả khán đài, cũ", "KB-03, cả khán đài"]), "sân khác": (700, ["KB-09, cả khán đài"])}

        def __init__(self, s, actor, key):
            self.s, self.actor, self.key = s, actor, key

        def stand(self, key):
            return SimpleNamespace(id=key, venue_id=key, name=key, facts={"design_seats": self.sites[key][0], "place": {"code": "A", "x": 0, "y": 0, "turn": 0}})

        product_stands = lambda self: [self.stand(k) for k in self.sites]  # noqa: E731
        product_stand = lambda self: (self.stand(self.key), None)  # noqa: E731
        tier_stands = lambda self: [self.stand(self.key)]  # noqa: E731
        tier_options = lambda self: [option(n) for n in self.sites[self.key][1]]  # noqa: E731
        scenarios = lambda self: []  # noqa: E731

    monkeypatch.setattr(ask, "Workflow", Fake)
    here = Fake(None, None, "thường")
    assert [(o["name"][:5], bool(o.get("elsewhere"))) for o in ask.whole_options(here)] == [("KB-01", False), ("KB-02", False), ("KB-03", True)]
    assert ask.codes(here, "KB-03 với KB-09") == (["KB-09"], ["KB-03"])


def test_follow_up_does_not_lose_the_scenario(flow):  # noqa: F811
    """Hỏi nối tiếp mà mô hình gọi nhầm hàm của một khu: được chỉ sang hàm của cả khán đài, và không được nói là không có KB-01."""
    assert "whole_crowding" in talk.look_up(flow, Call("1", "crowding", {"scenario": "KB-01"}))["error"]
    assert talk.look_up(flow, Call("1", "crowding", {"scenario": "KB-09"}))["about"] == "chưa có"

    class Wrong:
        asked = 0

        def reply(self, rules, turns, tools):
            self.asked += 1
            return Turn("model", "Không có kịch bản tên “KB-01”.")

    model = Wrong()
    r = talk.answer(flow, model, "Chỗ đó mỗi người phải chờ bao lâu?", [("KB-01 ùn nhất ở đâu?", "Ở hành lang khu A.")])
    assert model.asked > 1 and "Không có kịch bản" not in r["answer"]


def test_result_tells_the_slowest_area_and_how_late(flow):  # noqa: F811
    r = ask.call(flow, "whole_result", {"scenario": "KB-02"})
    assert r["slowest_area"] == "Khu A" and [a["over_limit_seconds"] for a in r["areas"]] == [round(mean(OVER) - 480, 1), round(mean(OVER) - B_EARLIER - 480, 1)]
    assert not [a for a in ask.call(flow, "whole_result", {"scenario": "KB-01"})["areas"] if "over_limit_seconds" in a]


def test_enough_runs_are_not_called_too_few(flow):  # noqa: F811
    """KB-04 có người ở đúng chỗ vật rơi nên không lượt nào còn 0 người, nhưng đã chạy đủ 10 lượt."""
    assert ask.call(flow, "whole_result", {"scenario": "KB-04"})["runs_done"] == 10
    assert not [x for x in ask.call(flow, "whole_result", {"scenario": "KB-04"})["warnings"] if "lượt dùng được" in x]
    assert [x for x in ask.call(flow, "whole_result", {"scenario": "KB-03"})["warnings"] if "Mới có 3 lượt dùng được" in x]


def test_only_absent_codes_are_unknown(flow):  # noqa: F811
    assert ask.unknown_codes(flow, "KB-01, KB-2, kb05 và KB-07, KB 8, KB-07") == ["KB-07", "KB-08"] and ask.unknown_codes(flow, "Khu A có 90 ghế?") == []


def test_facts_behind_the_answers(flow):  # noqa: F811
    r = ask.call(flow, "whole_result", KB(5))
    assert r["runs_done"] == 10 and r["runs_everyone_out"] == 9 and r["people_not_out"] == {"mean": 16.2, "min": 16, "max": 18}
    assert "không đạt" in r["verdict"] and any("lượt còn người kẹt" in x for x in r["warnings"]) and [a["name"] for a in r["areas"]] == ["Khu A", "Khu B"]
    r = ask.call(flow, "whole_compare", KB(1))
    assert r["pairs"] == 10 and r["conclusion"] == "theo phiếu nhanh hơn ở mọi cặp lượt"
    assert "có cặp chậm hơn" in ask.call(flow, "whole_compare", KB(4, second="led"))["conclusion"]


@pytest.mark.skipif(os.environ.get("EVAC_LLM_CHECK") != "1", reason="chỉ chạy khi muốn thử mô hình thật")
def test_real_model(flow, truth):  # noqa: F811
    model, wrong, fixed = language_model.chosen(), [], 0
    assert model, "Chưa có GEMINI_API_KEY hoặc EVAC_LLM_MODEL"
    model.patience, model.pace = 65, float(os.environ.get("EVAC_LLM_PACE") or 5)  # 5 giây một lần gọi là 12 lần mỗi phút
    for i, (text, tool, _, answer) in enumerate(QUESTIONS, 1):
        r = talk.answer(flow, model, text)
        fixed += r["by_rule"]
        ok = r["draft"] is not None and r["draft"]["blocked"] == [truth["last"]] if tool == "draft" else says(r["answer"], answer(truth), text)
        print(f"\n{i}. [{'đúng' if ok else 'SAI'}{', câu ghép sẵn' if r['by_rule'] else ''}] {text}\n   {r['answer']}\n   đáp án: {answer(truth)}", flush=True)
        if not ok:
            wrong.append(text)
    print(f"\nĐúng {len(QUESTIONS) - len(wrong)} trên {len(QUESTIONS)} câu, {fixed} câu phải dùng câu ghép sẵn. Mô hình: {model.name}")
    assert not wrong, wrong

"""Hàm tra số liệu cho agent: số phải khớp kết quả đã lưu, không có thì nói chưa có."""
from types import SimpleNamespace

import pytest

from agent import ask

NEAREST = [100, 110, 120, 105, 115, 108, 112, 118, 104, 109]


def option(mode, times, core="a", stuck=0):
    from results.summary import stats, verdict
    runs = [{"seed": i + 1, "status": "done", "remaining": 1 if i < stuck else 0, "engine_version": core,
             "summary": {"total_time": t, "remaining": 1 if i < stuck else 0, "groups": {}, "areas": {}, "hotspots": []}}
            for i, t in enumerate(times)]
    found = stats(runs)
    return {"id": mode, "request": {"mode": mode, "priority": None}, "people": 50, "runs": runs, "stats": found,
            "verdict": verdict(runs, found, 300), "stale": False, "old_core": False}


def flow(*options):
    return SimpleNamespace(options=lambda key: list(options), scenarios=lambda: [
        {"id": "x", "name": "Kín ghế", "people": 50, "blocked": [], "incident": None, "stale": False,
         "results": {o["request"]["mode"]: {"verdict": o["verdict"]} for o in options}}])


def test_result_matches_saved_runs():
    r = ask.result(flow(option("nearest", NEAREST)), "Kín ghế")
    assert r["total_seconds"] == {"mean": 110.1, "min": 100, "max": 120} and r["runs_everyone_out"] == 10
    assert r["verdict"] == "đạt" and r["evidence"]["seeds"] == list(range(1, 11)) and not r["warnings"]


def test_missing_is_said_not_guessed():
    w = flow(option("nearest", NEAREST[:3]))
    assert ask.result(w, "Kín")["about"] == "chưa có"  # không đoán tên gần giống
    assert ask.result(w, "Kín ghế", "plan")["about"] == "chưa có"
    assert ask.compare(w, "Kín ghế")["about"] == "chưa có"
    assert ask.crowding(w, "Kín ghế")["about"] == "chưa có"
    assert any("Mới có 3 lượt" in x for x in ask.result(w, "Kín ghế")["warnings"])


@pytest.mark.parametrize(("other", "says"), [
    ([t - 5 for t in NEAREST], "theo phiếu nhanh hơn ở mọi cặp lượt"),
    ([NEAREST[0] + 1, *(t - 5 for t in NEAREST[1:])], "chưa kết luận, có cặp nhanh hơn, có cặp chậm hơn"),
    ([t - 5 for t in NEAREST[:4]], "chưa kết luận, mới có 4 cặp lượt, cần 10")])
def test_compare_needs_every_pair(other, says):
    assert ask.compare(flow(option("nearest", NEAREST), option("plan", other)), "Kín ghế")["conclusion"] == says


def test_gain_does_not_depend_on_the_order_asked():
    w = flow(option("nearest", NEAREST), option("plan", [t - 5 - t % 2 for t in NEAREST]))
    one, other = ask.compare(w, "Kín ghế", "nearest", "plan"), ask.compare(w, "Kín ghế", "plan", "nearest")
    assert one["faster_by_seconds"] == other["faster_by_seconds"] == one["seconds_saved_by_second"] and one["conclusion"] == other["conclusion"]
    assert other["seconds_saved_by_second"]["mean"] < 0
    assert "faster_by_seconds" not in ask.compare(flow(option("nearest", NEAREST[:4]), option("plan", [t - 5 for t in NEAREST[:4]])), "Kín ghế")


def test_compare_refuses_two_cores_and_counts_stuck():
    assert "hai bản lõi" in ask.compare(flow(option("nearest", NEAREST), option("plan", NEAREST, "b")), "Kín ghế")["why"]
    r = ask.result(flow(option("nearest", NEAREST, stuck=1)), "Kín ghế")
    assert r["runs_with_people_left"] == 1 and "không đạt" in r["verdict"]

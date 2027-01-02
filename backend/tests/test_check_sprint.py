"""Bộ kiểm Sprint phải bắt được lỗi: mỗi bài làm hỏng đúng một chỗ của bộ số tốt rồi đòi đúng mục đó không đạt. Số ở đây là số bịa để thử."""
import copy
import json
from pathlib import Path

import pytest

from scripts import check_sprint, sprint_drill, sprint_rules as rules, sprint_tables as tables
from scripts.check_sprint import LIMITS, fill_pairs, hashes_of, in_order

CORE, OLD = "a" * 12, "b" * 12
SIZE = {"A": 500, "B": 300, "VIP": 200}


def run(code="KB-01", seed=1, core=CORE, left=0, kind=None):
    """Một lượt 1.000 người. left: số người còn ở khu A vì sự cố kind."""
    times = {"A": 400.0 + seed, "B": 380.0 + seed, "VIP": 300.0 + seed}
    areas = {a: {"people": n, "remaining": left if a == "A" else 0, "to_other": 0, "last_out": times[a], "limit": LIMITS["moc_giay"][a]} for a, n in SIZE.items()}
    seen = {"kind": kind, "hit": left, "cut_off": 0} if left else None
    if seen and kind is None:
        del seen["kind"]  # vật rơi không ghi kind
    return {"id": f"{code}-{core}-{seed}", "code": code, "seed": seed, "core": core, "people": 1000, "option": code, "remaining": left,
            "summary": {"people": 1000, "remaining": left, "total_time": times["A"] + 0.2, "areas": areas, "incident": seen, "chairs_waiting": 0,
                        "exits": {"A-1": 500 - left, "B-1": 300, "VIP-1": 200}, "pairs": {"count": 100, "apart": 0, "max_gap": 2.0},
                        "hotspots": {"A": [{"place": "loi-1", "lasting": 90.0 + seed, "queue": 40}], "B": [{"place": "loi-1", "lasting": 80.0, "queue": 30}]},
                        "zones": {"A-1-trai-tren": {"A-1": 200}, "A-1-phai": {"A-1": 300 - left} | ({rules.STAY: left} if left else {}),
                                  "B-1-trai": {"B-1": 300}, "VIP-1-trai": {"VIP-1": 200}}}}


def good(code="KB-01", **more):
    return [run(code, n, **more) for n in range(1, 11)]


def exits(runs):
    return {r["id"]: rules.by_block(r["summary"]["zones"]) for r in runs}


def result(runs, code="KB-01"):
    """{thứ tự mục: đạt hay không}: lượt, kẹt, cặp, kết luận, cửa."""
    return dict(zip(("runs", "stuck", "pairs", "verdict", "doors"), rules.scenario(code, runs, CORE, exits(runs), LIMITS)))


def only_fails(runs, *names, code="KB-01"):
    got = result(runs, code)
    assert {k for k, i in got.items() if i.ok is not True} == set(names), got
    return got


def test_good_runs_pass():
    only_fails(good())
    only_fails(good("KB-05", left=5, kind="fire"), code="KB-05")


def test_missing_repeated_or_old_runs():
    only_fails(good()[:9], "runs", "verdict")
    only_fails([*good()[:9], run(seed=9)], "runs")
    got = only_fails([*good()[:9], run(seed=10, core=OLD)], "runs", "verdict")
    assert OLD in got["runs"].found
    copied = good()
    copied[9]["summary"] = copy.deepcopy(copied[0]["summary"])
    only_fails(copied, "runs")
    assert all(i.ok is not True for i in result([]).values())


def test_one_person_left_is_caught():
    runs = good()
    s = runs[5]["summary"]
    runs[5]["remaining"] = s["remaining"] = s["areas"]["A"]["remaining"] = 1
    s["exits"]["A-1"] -= 1
    s["zones"]["A-1-phai"] = {"A-1": 299, rules.STAY: 1}
    assert "seed 6 kẹt 1" in only_fails(runs, "stuck")["stuck"].found
    # kẹt thêm một người ngoài số không ra được vì cháy
    runs = good("KB-05", left=5, kind="fire")
    runs[2]["summary"]["incident"]["hit"] = 4
    only_fails(runs, "stuck", code="KB-05")


def test_only_fire_excuses_people_left():
    """Theo yêu cầu gốc thì còn người vì vật rơi là không đạt. Cách tính tạm cho đạt nhưng phải đánh dấu chờ xác nhận và ghi số người."""
    runs = good("KB-04", left=5)
    strict = rules.nobody_left("KB-04", runs, LIMITS | {"su_co_tru_cho_xac_nhan": []})
    assert strict.ok is False and "5 đến 5 người" in strict.found
    now = rules.nobody_left("KB-04", runs, LIMITS)
    assert now.ok is True and now.waiting and "5 đến 5 người" in now.found and "theo yêu cầu gốc" in now.found
    fire = rules.nobody_left("KB-05", good("KB-05", left=5, kind="fire"), LIMITS)
    assert fire.ok is True and not fire.waiting
    other = rules.nobody_left("KB-05", good("KB-05", left=5, kind="lạ"), LIMITS)
    assert other.ok is False and not other.waiting  # sự cố loại khác không được trừ


@pytest.mark.parametrize("allowed", [[], [None]])
def test_stuck_elsewhere_is_not_hidden_by_the_fallen_object(allowed):
    """KB-04 còn 6 người, 5 người do vật rơi chặn, 1 người kẹt chỗ khác: dù có trừ vật rơi hay không cũng phải báo."""
    runs = good("KB-04", left=6)
    runs[3]["summary"]["incident"]["hit"] = 5
    found = rules.nobody_left("KB-04", runs, LIMITS | {"su_co_tru_cho_xac_nhan": allowed})
    assert found.ok is False and "seed 4 kẹt 1 người" in found.found


def test_hidden_people_are_caught():
    runs = good()
    runs[0]["summary"]["exits"]["A-1"] -= 1
    only_fails(runs, "stuck")


def test_pairs():
    runs = good()
    for r in runs:
        r["summary"]["pairs"]["apart"] = 1
    only_fails(runs)  # đúng 1% vẫn đạt
    runs[0]["summary"]["pairs"]["apart"] = 2
    only_fails(runs, "pairs")
    del runs[0]["summary"]["pairs"]
    assert only_fails(runs, "pairs")["pairs"].ok is None


def test_late_is_a_valid_conclusion_but_changed_limit_is_not():
    runs = good()
    runs[0]["summary"]["areas"]["VIP"]["last_out"] = 361.0
    assert only_fails(runs)["verdict"].found.startswith("không đạt")
    runs = good()
    for r in runs:
        r["summary"]["areas"]["VIP"]["limit"] = 480
    only_fails(runs, "verdict")


def test_people_lost_to_fire_mean_not_passed():
    """Người không ra được vì cháy không tính là kẹt, nhưng kịch bản đó không được kết luận là đạt."""
    assert result(good("KB-05", left=5, kind="fire"), "KB-05")["verdict"].found.startswith("không đạt")
    assert result(good())["verdict"].found.startswith("đạt")


def test_door_table():
    for change in ({"A-1": 199}, {"A-1": 200, "B-1": 1}):
        runs = good()
        runs[3]["summary"]["zones"]["A-1-trai-tren"] = change
        only_fails(runs, "doors")
    runs = good()  # tổng vẫn đủ nhưng ghi nhầm cửa 20 người
    runs[3]["summary"]["zones"]["A-1-trai-tren"] = {"A-1": 180, "B-1": 20}
    only_fails(runs, "doors")
    runs = good()  # tổng vẫn đủ nhưng lẫn khu
    runs[3]["summary"]["zones"] |= {"A-1-trai-tren": {"A-1": 199}, "B-1-trai": {"B-1": 300, "A-1": 1}}
    only_fails(runs, "doors")
    assert rules.doors("KB-01", good(), {}, LIMITS).ok is None


def people(**change):
    return [{"core": CORE, "case": c, "seed": n, "time": change.get("t" + c, m[0]), "left": change.get("left", 0)}
            for c, m in LIMITS["nguoi_that_giay"].items() for n in range(1, 11)]


def test_real_people():
    assert rules.real_people(people(), LIMITS).ok is True
    assert rules.real_people(people(t2=107 * 1.101), LIMITS).ok is False
    assert rules.real_people(people(t1=170), LIMITS).ok is True  # lệch 9,6% và 5,0%
    assert rules.real_people(people(t1=198), LIMITS).ok is False  # trong 10% của lần đo 188 nhưng ngoài 10% của lần đo 179
    assert rules.real_people(people(left=1), LIMITS).ok is False
    assert rules.real_people(people()[:-1], LIMITS).ok is None


def test_real_people_at_the_doors():
    real = LIMITS["nguoi_that_dong_cua_giay"]

    def sheet(core=CORE, note="", **change):
        lines = [f"| Khán đài ({c}) | 300 | {t} | {rules.vi(change.get(c, t * 0.93))} | 1 đến 2 | x | Đạt{note if c == 'MU16' else ''} | 9 |" for c, t in real.items()]
        return f"**Chia nhóm tuổi và đóng một cánh cửa, lõi `{core}`, mỗi ca 10 lượt.** Ca:\n\n| Kịch bản | a |\n|---|---|\n" + "\n".join(lines) + "\n\n- Hết."

    def ok(text, rows=()):
        return rules.doors_people(list(rows), text, CORE, LIMITS).ok
    assert ok(sheet()) is True
    assert ok(sheet(MU24=128.5)) is False  # lệch 10,1%
    assert ok(sheet(note=", 9 lượt; 1 lượt còn 2 người kẹt")) is False
    assert ok(sheet(core=OLD)) is None  # bảng của lõi khác thì không lấy
    rows = [{"core": CORE, "case": "MU24", "seed": s, "time": 128.5, "left": 0} for s in range(10)]
    assert ok(sheet(), rows) is False
    near = [r | {"time": 129.2} for r in rows]
    assert ok(sheet(), near) is True
    assert ok(sheet(MU24=128.5), near) is False  # hai máy ra hai kết luận thì không lấy bộ đẹp hơn


def log(last="đúng", answer="Mất 413,6 giây.", count=20, end=True):
    asked = [f"{n}. [đúng] Câu {n}?\n   {answer}\n   đáp án: 413.6\n" for n in range(1, count)] + [f"{count}. [{last}] Câu?\n   {answer}\n   đáp án: 413.6\n"]
    return "\n".join(asked) + (f"\nĐúng {count} trên 20 câu, 0 câu phải dùng câu ghép sẵn.\n" if end else "")


def test_agent(tmp_path):
    (tmp_path / "ask.py").write_bytes(b"x = 1\n")
    code = "".join(f"{h} *ask.py\n" for h in sorted(rules._hashes(tmp_path / "ask.py"))[:1])

    def ok(*texts, hashes=code):
        return rules.agent([(str(n), t) for n, t in enumerate(texts)], {str(n): hashes for n in range(len(texts))}, tmp_path, LIMITS).ok
    assert ok(log(), log()) is True
    assert ok(log("sai"), log(), "Mô hình: x. Đang hỏi 20 câu", log()) is True  # lần chưa hỏi được câu nào không tính
    assert ok(log(), log("sai")) is False
    assert ok(log(), log("đúng, câu ghép sẵn")) is True
    assert ok(log(), log("sai"), log()) is False  # đúng, sai, đúng không phải hai lần liền
    assert ok(log(), log(count=14, end=False), log()) is False  # dở dang cắt chuỗi
    assert ok(log(), log(answer="Mất 431,6 giây.")) is False  # ghi đúng nhưng số sai
    assert ok(log(), log(answer="Khoảng bảy phút.")) is False
    assert ok(log()) is None
    assert ok(log(), log(), hashes="") is False
    (tmp_path / "ask.py").write_bytes(b"x = 2\n")
    assert ok(log(), log()) is False  # code đã đổi sau khi hỏi


def test_logs_are_read_in_time_order(tmp_path):
    import os
    for n, name in enumerate(("lan-9.txt", "lan-10.txt")):
        (tmp_path / name).write_text("x", encoding="utf-8")
        os.utime(tmp_path / name, (n, n))
    assert [p.name for p in in_order(str(tmp_path / "*.txt"))] == ["lan-9.txt", "lan-10.txt"]
    (tmp_path / "ma-code-lan-8-9.sha").write_text("x", encoding="utf-8")
    assert list(hashes_of(in_order(str(tmp_path / "*.txt")), str(tmp_path / "ma-code-*"))) == ["lan-9.txt"]


def test_code_results():
    fine = {"where": "máy này", "pytest": {"tests": 9, "failures": 0, "errors": 0, "skipped": 1}, "lint": 0, "build": 0}
    assert [i.ok for i in rules.code(fine)] == [True, True]
    assert [i.ok for i in rules.code(fine | {"pytest": fine["pytest"] | {"failures": 1}})] == [False, True]
    assert [i.ok for i in rules.code(fine | {"lint": 1})] == [True, False]
    assert [i.ok for i in rules.code({"where": "GitHub", "jobs": {"backend ()": "success", "backend (pg)": "failure", "frontend": "success"}})] == [False, True]
    assert [i.ok for i in rules.code({"where": "GitHub", "jobs": {"backend": "success"}})] == [True, False]
    assert [i.ok for i in rules.code(None)] == [None, None]


@pytest.fixture
def papers():
    runs = {c: good(c, **({"left": 5, "kind": "fire"} if c == "KB-05" else {})) for c in LIMITS["kich_ban"]}
    made = tables.build(LIMITS, CORE, runs, exits([r for rows in runs.values() for r in rows]), people())
    out = "KB-10 và KB-14 trong bảng giao việc: ngoài phạm vi.\n"
    docs = {name: f"<!--SPRINT-LOI-->\nLõi `{CORE}`, trung bình 405,7 giây.\n" * 1
            + "\n".join(f"<!--SPRINT:{w}-->\n{made[w]}\n<!--/SPRINT-->" for w in wanted) + "\n<!--/SPRINT-LOI-->\n" + out for name, wanted in tables.WHERE.items()}
    return docs, made


def test_papers_match_database(papers):
    docs, made = papers
    assert [i.ok for i in tables.check(docs, made, CORE, LIMITS)] == [True, True], tables.check(docs, made, CORE, LIMITS)
    assert sum(float(x.replace(",", ".")) for x in made["cua"].splitlines()[2].split(" | ")[3:] if x.strip("| ")[0].isdigit() for x in [x.strip("| ")]) == 500

    def bad(old, new, name="kiem-chung.md"):
        assert old in docs[name]
        return [i for i in tables.check(docs | {name: docs[name].replace(old, new, 1)}, made, CORE, LIMITS) if i.ok is not True]
    assert "405,8" in bad("| 405,7 |", "| 405,8 |")[0].found  # sửa một số trong bảng
    assert "999,9" in bad("trung bình 405,7", "trung bình 999,9")[0].found  # số trong câu chữ
    assert OLD in bad(f"`{CORE}`", f"`{OLD}`")[0].found
    assert "tong" in bad("SPRINT:tong", "SPRINT:khac")[0].found
    assert "KB-14" in bad("KB-14", "KB-11", "nghiem-thu.md")[0].found
    assert [i.ok for i in tables.check(docs, {}, CORE, LIMITS)] == [None, None]


def test_tables_are_written_back(papers, tmp_path):
    docs, made = papers
    file = tmp_path / "kiem-chung.md"
    file.write_text(docs[file.name].replace("| 405,7 |", "| 1,0 |"), encoding="utf-8")
    tables.write([file], made)
    assert file.read_text(encoding="utf-8") == docs[file.name]


def test_no_table_when_a_scenario_is_short():
    runs = {c: good(c) for c in LIMITS["kich_ban"]} | {"KB-03": good("KB-03")[:9]}
    assert tables.build(LIMITS, CORE, runs, {}, []) == {}


def test_queue_drill_rules():
    ids = ["1", "2"]
    seen = [{"1": "queued", "2": "queued"}, {"1": "running", "2": "queued"}, {"1": "done", "2": "running"}, {"1": "done", "2": "done"}]
    done = [(i, "done", 1, 0) for i in ids]

    def problems(seen=seen, done=done, alive=False):
        return sprint_drill.judge_drill(ids, seen, seen[1], done, alive)[0]
    assert not problems()
    assert "API" in problems(alive=True)[0]
    assert "không xong" in problems(done=[done[0], ("2", "failed", 3, 9)])[0]
    assert "không xong" in problems(done=[done[0], ("2", "done", 2, 0)])[0]
    assert "cùng lúc" in problems(seen=[*seen, {"1": "running", "2": "running"}])[0]
    assert "chạy trước" in problems(seen=[seen[0], {"1": "queued", "2": "running"}, seen[3]])[0]


def test_queue_drill_is_read_from_github():
    """Chỉ đạt khi bài diễn tập có để lại số và mọi lượt thử backend đều xanh."""
    def read(said, **jobs):
        return sprint_drill.from_ci({"where": "GitHub, commit abc", "jobs": jobs, "drill": said})
    assert read(["cả 4 lượt vẫn xong"] * 2, backend1="success", backend2="success").ok is True
    assert read(["cả 4 lượt vẫn xong"], backend1="success", backend2="failure").ok is False
    assert read([], backend="success").ok is None and sprint_drill.from_ci(None).ok is None
    assert read(["cả 4 lượt vẫn xong"], frontend="success").ok is None


def test_report_splits_but_keeps_every_item():
    """Tách hai phần thì mục nhóm tự đặt thêm vẫn còn, vẫn ghi không đạt và vẫn tính vào tổng."""
    items = rules.scenario("KB-01", good(), CORE, exits(good()), LIMITS) + [
        rules.Item("So với người thật, lệch tối đa 10%", True, "x", ""), rules.Item("So với người thật, ca mở và đóng cánh cửa, lệch tối đa 10%", False, "MU24 -10,1%", "Code")]
    text = check_sprint.report(items, CORE, "thử")
    given, extra = text.split("## Nhóm tự kiểm thêm: 2 trên 3 mục đạt")
    assert "**6 trên 7 mục đạt.**" in given and "bảng giao việc: 4 trên 4 mục đạt" in given
    assert "| KHÔNG ĐẠT | MU24 -10,1% |" in extra and "không ai kẹt, " in extra and all(f"| {i.name} |" in text for i in items)


def test_limits_are_the_agreed_ones():
    """Đổi ngưỡng là phải sửa cả ở đây, để không ai hạ ngưỡng mà không thấy."""
    found = json.loads((Path(__file__).parents[1] / "scripts" / "sprint_limits.json").read_text(encoding="utf-8"))
    assert found["luot_toi_thieu"] == 10 and found["nguoi_ket_toi_da"] == 0 and found["cap_tach_toi_da"] == 0.01 and found["su_co_duoc_tru"] == ["fire"]
    assert found["su_co_tru_cho_xac_nhan"] in ([None], [])  # vật rơi, tạm trừ; mục đạt nhờ nó luôn mang chữ chờ xác nhận
    assert found["moc_giay"] == {"A": 480, "B": 480, "VIP": 360} and found["lech_nguoi_that"] == 0.10 and found["lech_dem_cua"] == 0.01
    assert found["nguoi_that_dong_cua_giay"] == {"MU11": 94, "MU16": 138, "MU21": 113, "MU24": 143}
    assert found["cau_hoi_agent"] == 20 and found["lan_dung_lien_tiep"] == 2 and len(found["kich_ban"]) == 5


def test_pairs_only_come_from_the_same_run(tmp_path):
    summary = {"total_time": 400.0, "remaining": 0}
    (tmp_path / "a.json").write_text(json.dumps({"option": "o", "seed": "3", "core": "1.4.3/" + "a" * 64, "summary": summary,
                                                 "pairs": {"count": 259, "apart": 1, "most": 5.2}}), encoding="utf-8")

    def filled(**change):
        run = {"option": "o", "seed": 3, "core": "a" * 12, "remaining": 0, "summary": dict(summary)} | change
        fill_pairs([run], str(tmp_path / "*.json"))
        return run["summary"].get("pairs")
    assert filled()["apart"] == 1
    for wrong in ({"seed": 4}, {"core": "b" * 12}, {"option": "p"}, {"remaining": 2}, {"summary": {"total_time": 401.0}}):
        assert filled(**wrong) is None
    assert filled(summary=summary | {"pairs": {"apart": 7}})["apart"] == 7  # số trong database được ưu tiên


@pytest.mark.parametrize("x, digits, text", [(193.25, 1, "193,3"), (67.25, 1, "67,3"), (3717, 0, "3.717"), (0.5, 0, "1"), (1234.56, 1, "1.234,6"), (-3.75, 1, "-3,8")])
def test_numbers_round_half_up(x, digits, text):
    assert rules.vi(x, digits) == text


def test_saved_sheet_is_read_only_for_its_own_run(tmp_path, monkeypatch):
    import db
    monkeypatch.setattr(db, "DATA", tmp_path)
    (tmp_path / "m1.cua.json").write_text(json.dumps({"kb": "KB-03", "seed": 4, "zones": {"A-1-trai-tren": {"A-1": 3}, "A-1-phai-duoi": {"A-1": 2, "chưa ra": 1}}}), encoding="utf-8")
    mine = {"id": "m1", "code": "KB-03", "seed": 4}
    assert check_sprint._from_sheet(mine) == {"A-1": {"A-1": 5, "chưa ra": 1}}
    assert check_sprint._from_sheet(mine | {"seed": 5}) is None
    assert check_sprint._from_sheet(mine | {"code": "KB-02"}) is None
    assert check_sprint._from_sheet(mine | {"id": "m2"}) is None

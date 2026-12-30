"""Nhận: hai khu giả định nối bằng hành lang, các lượt đã chạy. Trả: kiểm kết luận, phiếu và việc duyệt cho cả khán đài."""
import copy
import uuid

import pytest

from db import Option, Run, session
from results.acceptance import conclude
from runs.request import CORE
from results.tier_sheet import judge, times_of

from .test_api import client, engineer, login  # noqa: F401
from .test_tier_run import add, finish, venue  # noqa: F401


def summary(a, b, total=None, stuck=0, waiting=0):
    def area(t, left=0):
        return {"people": 100, "remaining": left, "to_other": 0, "last_out": t, "limit": 240}
    return {"total_time": total or max(a, b), "remaining": stuck, "areas": {"A": area(a, stuck), "B": area(b)}, "chairs_waiting": waiting}


def runs(pairs, **more):
    return [{"status": "done", "summary": summary(a, b, **more)} for a, b in pairs]


NAMES, STEADY = {"A": "Khu A", "B": "Khu B"}, [(150 + i % 3, 120 + i % 2) for i in range(12)]


def test_same_rules_as_a_single_area():
    found = judge(NAMES, runs(STEADY), {})
    alone = conclude([float(a) for a, _ in STEADY], 12, 0, 240)
    assert found["state"] == alone["state"] == "ok" and found["fit"]["bound"] == alone["fit"]["bound"]
    assert [c["found"] for c in found["checks"][:4]] == [c["found"] for c in alone["checks"]]


def test_clock_of_the_engine_is_used():
    """last_out đọc từ khung hình, sớm hơn đồng hồ của lõi. Khu ra sau cùng phải bằng đúng total_time như kịch bản một khu."""
    assert times_of(summary(218.0, 164.4, total=218.5)) == {"A": 218.5, "B": 164.9}


@pytest.mark.parametrize("change, state", [
    (lambda r: r[3]["summary"]["areas"]["B"].update(last_out=241.0) or r[3]["summary"].update(total_time=241.0), "over"),
    (lambda r: r[3]["summary"]["areas"]["B"].update(remaining=1), "stuck"),
    (lambda r: r[3].update(status="running", summary=None), "running"),
    (lambda r: r[3].update(status="failed", summary=None), "failed"),
    (lambda r: r.__delitem__(slice(9, None)), "few")])
def test_worst_area_decides(change, state):
    r = runs(STEADY)
    change(r)
    assert judge(NAMES, r, {})["state"] == state


def test_waiting_chairs_are_never_a_clean_pass():
    found = judge(NAMES, runs(STEADY, waiting=2), {})
    assert found["state"] == "noted" and "2 xe lăn" in found["notes"][0]


def test_nothing_done_yet():
    assert judge(NAMES, [{"status": "queued", "summary": None}], {})["state"] == "running"
    assert judge(NAMES, [{"status": "canceled", "summary": None}], {})["fit"] is None


@pytest.fixture(scope="module")
def ran(client, venue):  # noqa: F811
    """Một lượt thật, chép thành mười lượt để khỏi chờ. Chỉ dùng để thử việc duyệt."""
    login(client, "engineer")
    made = add(client, venue, share=1, plan=True, shut=["A-2"])
    assert made.status_code == 202, made.text
    done = finish(client, venue, made.json()["id"])
    assert done["approval"]["status"] == "draft" and done["can_sheet"]
    return done


def ten(key):
    with session() as s:
        first = s.query(Run).filter_by(option_id=key).first()
        for seed in range(2, 11):
            s.add(Run(id=uuid.uuid4().hex, option_id=key, engine_version=CORE, seed=seed, status="done", remaining=0, summary=copy.deepcopy(first.summary)))
        s.commit()


def test_sheet_says_what_was_simulated(client, venue, ran):  # noqa: F811
    sheet = client.get(f"product/tier/options/{ran['id']}/sheet", **venue).json()
    out = {}
    for line in sheet["lines"]:
        out[line["exit"]] = out.get(line["exit"], 0) + line["people"]
    assert sum(out.values()) == ran["people"] and "A-2" not in out
    used = {d: n for d, n in ran["exits"].items() if n}
    assert set(out) == set(used) and sum(abs(out[d] - used[d]) for d in used) <= 2 * sum(line["other"] for line in sheet["lines"])
    assert all(r["exit"] != "A-2" for r in sheet["rows"]) and sheet["staff"] == sum(r["staff"] for r in sheet["rows"])


def test_submit_reject_and_approve(client, venue, ran):  # noqa: F811
    key = ran["id"]
    assert client.post(f"options/{key}/submit", **venue).status_code == 409  # mới một lượt
    ten(key)
    assert client.post(f"options/{key}/approve", **venue).status_code == 403
    login(client, "viewer")
    seen = next(o for o in client.get("product/tier/options", **venue).json() if o["id"] == key)
    assert seen["approval"] is None and client.get(f"product/tier/options/{key}/sheet", **venue).status_code == 403
    login(client, "engineer")
    sent = client.post(f"options/{key}/submit", **venue)
    assert sent.status_code == 200 and sent.json()["approval"]["status"] == "pending" and sent.json()["verdict"]["count"] == 10
    assert client.post(f"product/tier/options/{key}/cancel", **venue).status_code == 409
    login(client, "reviewer")
    assert client.post(f"options/{key}/reject", json={"reason": " "}, **venue).status_code == 422
    assert client.post(f"options/{key}/reject", json={"reason": "Thiếu người ở lối A1"}, **venue).json()["approval"]["status"] == "returned"
    login(client, "engineer")
    client.post(f"options/{key}/submit", **venue).raise_for_status()
    login(client, "reviewer")
    assert client.post(f"options/{key}/approve", **venue).json()["approval"]["status"] == "approved"
    login(client, "viewer")
    assert client.get(f"product/tier/options/{key}/sheet", **venue).status_code == 200


def test_old_option_gets_its_sheet_when_sent(client, venue, ran):  # noqa: F811
    """Phương án tạo trước khi có phiếu cho cả khán đài thì chưa có dòng nào trong bảng approval."""
    with session() as s:
        old = s.get(Option, ran["id"])
        key = uuid.uuid4().hex
        s.add(Option(id=key, organization_id=old.organization_id, people=old.people, input_hash=old.input_hash, request=old.request, runs=[
            Run(id=uuid.uuid4().hex, engine_version=CORE, seed=i + 1, status="done", remaining=0, summary=copy.deepcopy(old.runs[0].summary)) for i in range(10)]))
        s.commit()
    assert client.post(f"options/{key}/submit", **venue).json()["approval"]["status"] == "pending"


def test_no_sheet_with_an_incident_or_a_thin_crowd(client, venue):  # noqa: F811
    fallen = {"aisle": 2, "row_from": 3, "row_to": 4, "at": 8}
    for body in ({"where": "B", "incident": fallen, "share": 1}, {"share": 0.4}, {"share": 1}):
        made = add(client, venue, **body).json()
        client.post(f"product/tier/options/{made['id']}/cancel", **venue)
        assert not made["can_sheet"] and made["approval"] is None
        assert client.get(f"product/tier/options/{made['id']}/sheet", **venue).status_code == 409


def test_extend_adds_only_missing_runs(client, venue):  # noqa: F811
    made = add(client, venue, share=1, plan=True)
    key = made.json()["id"]
    assert client.post(f"options/{key}/extend", **venue).status_code == 409  # còn đang chạy
    finish(client, venue, key)
    more = client.post(f"options/{key}/extend", **venue)
    assert more.status_code == 202 and [r["seed"] for r in more.json()["runs"]] == list(range(1, 11))
    client.post(f"product/tier/options/{key}/cancel", **venue).raise_for_status()


def test_waiting_for_the_stuck_is_not_added_to_other_areas():
    areas = {"A": {"people": 5, "last_out": 468.4}, "B": {"people": 5, "last_out": 406.0}, "VIP": {"people": 5, "last_out": 460.0, "at_limit": 467.2}}
    assert times_of({"total_time": 558.6, "areas": areas}) == {"A": 468.4, "B": 406.0, "VIP": 467.2}
    assert times_of({"total_time": 468.65, "areas": areas})["B"] == pytest.approx(406.25)

"""Nhận: hai khu giả định đặt chung mặt bằng. Trả: kiểm tra năm kịch bản cả khán đài: dựng đủ, không xếp trùng, đổi yếu tố thì đúng chỗ đó đổi."""
import pytest

from db import Run
from runs.tier import TierInput
from scripts.five import Change
from scripts.five_wide import bodies, queued
from stands.spec import stand_of
from workflow import Workflow

from .test_api import client  # noqa: F401
from .test_five import desk
from .test_tier_run import load_tier
from .test_tunnels import tunnel_spec


@pytest.fixture(scope="module")
def home(client, tmp_path_factory):  # noqa: F811
    return load_tier(tmp_path_factory.mktemp("nam"), {"A": tunnel_spec(), "B": tunnel_spec()})["B"]["headers"]["x-stand"]


def opened(w, home):
    """Cùng phiên đó, đang mở khu B."""
    return Workflow(w.s, w.actor, home)


def table(w, **change):
    """{số: (các yêu cầu theo từng cách đi, lý do không dựng được)}"""
    return {n: ([] if why else [TierInput(name=name, **{"shut": []} | common | way) for way in ways], why)
            for n, name, ways, common, why in bodies(w, "B", Change(**change))}


def test_five_built_and_not_queued_twice(home):
    with desk() as w:
        w = opened(w, home)
        found = table(w)
        assert list(found) == [1, 2, 3, 4, 5] and not any(why for _, why in found.values())
        for n in (1, 2, 4, 5):
            for body in found[n][0]:
                assert not queued(w, body)
                w.run_tier(body)
                assert queued(w, body) and queued(w, body.model_copy(update={"name": "tên khác"}))
        for n in (1, 2):
            walk, sheet = found[n][0]
            assert not walk.plan and sheet.plan and walk.shut == sheet.shut
        alone, led = found[4][0]
        assert not alone.led and led.led and alone.incident == led.incident and alone.where == "B"
        together, first = found[5][0]
        assert not together.first and first.first == ["B"] and first.head_start
        assert together.incident == first.incident and first.incident.kind == "fire" and first.where == "B"


def test_canceled_or_old_core_runs_are_queued_again(home):
    with desk() as w:
        w = opened(w, home)
        body = table(w)[1][0][0]
        key = w.run_tier(body)["id"]
        run = w.s.query(Run).filter_by(option_id=key).one()
        for change in ({"status": "canceled"}, {"status": "done", "engine_version": "cu/0"}):
            for k, v in change.items():
                setattr(run, k, v)
            w.s.flush()
            assert not queued(w, body)


def test_change_touches_only_its_scenario(home):
    with desk() as w:
        w = opened(w, home)
        base = table(w)
        plain = {n: [b.model_dump(exclude={"name", "headcounts"}) for b in v[0]] for n, v in base.items()}

        def moved(**change):
            now = {n: [b.model_dump(exclude={"name", "headcounts"}) for b in v[0]] for n, v in table(w, **change).items()}
            return [n for n in plain if now[n] != plain[n]]
        assert moved(blocked=("A-1",)) == [2, 3]
        assert moved(aisle=1, rows=(1, 2), at=30) == [4, 5]
        fewer = table(w, level=45)
        assert [n for n in fewer if any(b.headcounts for b in fewer[n][0])] == [2]
        assert fewer[2][0][0].headcounts.keys() == {"B"}  # chỉ khu có lối bị chặn bớt khán giả


def test_fewer_people_only_in_the_shut_area(home):
    with desk() as w:
        w = opened(w, home)
        found = table(w)
        full, less = seated(w, found[2][0][0]), seated(w, table(w, level=45)[2][0][0])
        assert less["A"] == full["A"] and less["B"] == full["B"] * 45 // 100


def seated(w, body):
    """{mã khu: số khán giả}, khu không có danh sách riêng thì kín ghế."""
    areas = w.tier_request(body)["tier"]["areas"]
    return {a["code"]: len(stand_of(a["spec"]).seats if a["audience"] is None else a["audience"]) for a in areas}


@pytest.mark.parametrize("change", [{"aisle": 9}, {"aisle": 0}])
def test_missing_aisle_says_why(home, change):
    with desk() as w:
        assert [n for n, (_, why) in table(opened(w, home), **change).items() if why] == [4, 5]


@pytest.mark.parametrize("shut", [("A-9",), ("X-1",)])
def test_missing_exit_says_why(home, shut):
    with desk() as w:
        assert [n for n, (_, why) in table(opened(w, home), blocked=shut).items() if why] == [2, 3]

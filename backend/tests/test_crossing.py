"""Nhận: hai khu giả định nối bằng hành lang. Trả: kiểm tra việc đổi lối và kết quả từng khu."""
from dataclasses import replace

import numpy as np
import pytest
from shapely import Polygon, box

from evac.audience import by_share
from evac.movement.core import RADIUS
from evac.incidents.crossing import Blocked, chair_goals, close_doors, with_corridor
from evac.layout.drawing import stand_from
from evac.layout.from_stand import to_place
from evac.layout.join import Part, join
from evac.layout.place import PlaceError
from evac.tier import Closure, run_tier, thin
from evac.layout.wheelchair import add_chairs

from .test_wheelchair import bay_spec


def two(bays=False, full_rows=False):
    """Hai khu giong nhau, noi bang hanh lang phia sau; hang ghe cach nhau 2 m nen khong di ngang sang duoc.
    full_rows: hang ghe trong moi khu chay lien tu loi bac nay sang loi bac kia."""
    spec = bay_spec() if bays else bay_spec() | {"bays": []}
    if full_rows:
        spec["seats"] = [(3.85 + 0.6 * i, 0.4 + 0.8 * r) for r in range(8) for i in range(18)]
    stand = stand_from(spec)
    place = to_place(stand, ["1", "2"], by_share(stand))
    if bays:
        place = add_chairs(place, stand, seed=1)
    return join([Part("A", place), Part("B", place, x=20.0)], [(18.0, -9.0, 20.0, -5.0)])


@pytest.fixture(scope="module")
def tier():
    return two()


def test_corridor_links_exits_of_both_areas(tier):
    whole = with_corridor(tier, tier.ve["noi"])
    assert {"doc-A-1-A-2", "doc-A-2-B-1", "doc-B-1-A-2", "doc-B-1-B-2"} <= set(whole.doan)
    assert all(new.dich == old.dich and new.duong == [*old.duong, f"{old.dich}-ra"] for old, new in zip(tier.nguoi, whole.nguoi))


def test_people_cross_only_when_their_exit_is_shut(tier):
    whole = with_corridor(tier, tier.ve["noi"])
    moved = close_doors(whole, ["A-1", "A-2"])
    for old, new in zip(whole.nguoi, moved.nguoi):
        assert new.dich == ("B-1" if old.khu.startswith("A") else old.dich)
        assert new.khu == old.khu and new.cho == old.cho and new.di_cung == old.di_cung
    assert all(moved.nguoi[p.di_cung].dich == p.dich for p in moved.nguoi if p.di_cung is not None)


def test_without_a_corridor_there_is_no_way_across(tier):
    with pytest.raises(PlaceError, match="không còn lối ra"):
        close_doors(tier, ["A-1", "A-2"])
    with pytest.raises(PlaceError, match="Không có lối ra"):
        close_doors(tier, ["C-1"])


def test_joint_run_counts_who_crossed(tier, tmp_path):
    free = run_tier(tier, tmp_path / "a.sqlite", share=0.3)
    assert free["remaining"] == 0 and all(a["to_other"] == 0 and a["last_out"] > 0 for a in free["areas"].values())
    shut = run_tier(tier, tmp_path / "b.sqlite", share=0.3, shut=["A-1", "A-2"])
    a, b = shut["areas"]["A"], shut["areas"]["B"]
    assert shut["remaining"] == 0 and a["to_other"] == a["people"] > 0 and b["to_other"] == 0
    assert shut["exits"]["A-1"] == shut["exits"]["A-2"] == 0 and sum(shut["exits"].values()) == shut["people"] == free["people"]
    assert a["last_out"] > free["areas"]["A"]["last_out"]


def test_sample_can_leave_an_area_empty(tier, tmp_path):
    people = [next(p for p in tier.nguoi if p.khu.startswith(code) and p.di_cung is None) for code in ("A-", "B-")]
    done = run_tier(replace(tier, nguoi=people), tmp_path / "sample.sqlite", seed=3, share=0.1)
    assert done["people"] == done["areas"]["A"]["people"] == 1
    assert done["areas"]["B"] == {"people": 0, "remaining": 0, "to_other": 0, "last_out": 0.0,
                                  "limit": tier.ve["moc_tung_khu"]["B"]}


def test_blocked_area_hits_the_edge_of_a_wheelchair(tmp_path):
    tier = two(bays=True)
    chair = next(p for p in tier.nguoi if p.than)
    x, y = chair.cho
    area = box(x - RADIUS, y + (RADIUS + chair.than) / 2, x + RADIUS, y + chair.than)
    done = run_tier(tier, tmp_path / "edge.sqlite", share=0.1, closure=Closure(area, 0))
    assert done["incident"]["hit"] == 1 and done["remaining"] == 1


def test_fire_on_a_stair_sends_people_around(tmp_path):
    """Chay loi bac A-2 luc 5 giay: khong ai con di qua vung chay, nguoi khong ra duoc chi la nguoi trong vung hoac bi co lap."""
    tier = two(full_rows=True)
    done = run_tier(tier, tmp_path / "a.sqlite", share=0.5, closure=Closure(box(14.3, 1.5, 15.7, 3.5), 5.0))
    incident = done["incident"]
    assert incident["rerouted"] > 0 and done["remaining"] == incident["hit"] + incident["cut_off"]
    with pytest.raises(PlaceError, match="nằm trên mặt bằng"):
        Blocked(tier, box(100, 0, 101, 1), 5.0)


def test_wheelchairs_never_go_to_the_stairs(tmp_path):
    whole = with_corridor(two(bays=True), [(18.0, -9.0, 20.0, -5.0)])
    chairs = sum(p.than is not None for p in whole.nguoi)
    moved = close_doors(whole, ["A-1"])
    assert chairs == 8 and moved.ve["xe_lan_cho"] == 4 and sum(p.than is not None for p in moved.nguoi) == 4
    assert all(p.dich in chair_goals(whole) for p in moved.nguoi if p.than)
    assert not any("xe-lan" in d for p in moved.nguoi if not p.than for d in [p.dich, *p.duong])
    assert all(moved.nguoi[p.di_cung].di_cung == i for i, p in enumerate(moved.nguoi) if p.di_cung is not None)
    done = run_tier(two(bays=True), tmp_path / "a.sqlite", share=0.3, shut=["A-1"])
    assert done["remaining"] == 0 and done["chairs_waiting"] == 4


def test_a_share_of_the_crowd_keeps_pairs(tier):
    few = thin(tier, 0.4, np.random.default_rng(3))
    assert 0 < len(few.nguoi) < len(tier.nguoi)
    assert all(few.nguoi[p.di_cung].di_cung == i for i, p in enumerate(few.nguoi) if p.di_cung is not None)
    assert Polygon(few.vung["ngoai"]).equals(Polygon(tier.vung["ngoai"])) and replace(few, nguoi=tier.nguoi) == tier

from collections import Counter

import pytest

from evac.simulate import run
from evac.layout.stand import StandSpec, build_stand
from evac.layout.zones import nearest_plan, suggest_plan, zone_of, zone_sizes


def load(plan, sizes):
    total = Counter()
    for zone, door in plan.items():
        total[door] += sizes[zone]
    return max(total.values())


def test_zones_cover_every_seat():
    stand = build_stand(StandSpec())
    sizes = zone_sizes(stand)
    assert len(sizes) == 8 and sum(sizes.values()) == 480
    assert zone_of(stand, *stand.seats[0]) == "1-duoi"


def test_suggested_plan_shares_the_load_and_avoids_blocked_doors():
    stand = build_stand(StandSpec())
    sizes, doors = zone_sizes(stand), ["2", "3", "4"]
    plan = suggest_plan(stand, doors)
    assert set(plan) == set(sizes) and set(plan.values()) <= set(doors)
    assert load(plan, sizes) < load(nearest_plan(stand, doors), sizes)


def test_plan_is_obeyed_and_people_count_is_used(tmp_path):
    stand = build_stand(StandSpec(rows=2, aisles=2, doors=2, seats_per_side=2))
    seen = []
    everyone_to_2 = {z: "2" for z in zone_sizes(stand)}
    import pedpy

    r = run(stand, ["1", "2"], tmp_path / "a.sqlite", plan=everyone_to_2, people=10,
            on_progress=lambda t, left: seen.append(left))
    assert r.evacuated == 10 and r.remaining == 0 and seen[0] == 10
    last = pedpy.load_trajectory_from_jupedsim_sqlite(
        trajectory_file=tmp_path / "a.sqlite").data.sort_values("frame").groupby("id").x.last()
    assert (last > stand.width / 2).all()


def test_plan_to_closed_door_is_rejected(tmp_path):
    stand = build_stand(StandSpec(rows=2, aisles=2, doors=2, seats_per_side=2))
    with pytest.raises(ValueError):
        run(stand, ["1"], tmp_path / "a.sqlite", plan={"1-duoi": "2"})

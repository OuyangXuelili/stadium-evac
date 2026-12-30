"""Nhiều vùng cháy, nhiều chỗ vật rơi cùng một lượt, mỗi chỗ một giờ. Mặt bằng là giả định, chỉ để thử."""
import json

import numpy as np
import pytest
from pydantic import ValidationError
from shapely import Point

from evac.audience import by_share
from evac.layout.drawing import stand_from
from evac.incidents.exposure import Air, Level
from evac.incidents.fire import Fire, fire_area
from evac.layout.from_stand import to_place
from evac.analysis.hotspots import row_levels
from evac.incidents.incident import Incident, fallen_area
from evac.incidents.several import Several, part_of
from scenarios.situation import accounted, has_fallen, hazard

from .test_api import client, engineer, wait  # noqa: F401
from .test_fire import beside
from .test_incident import go, stand  # noqa: F401
from .test_situation import AREAS, add_version, crowd, version  # noqa: F401
from .test_stairwell import well_spec
from .test_tier_run import add, finish, venue  # noqa: F401


def inside(rows, fps, area, since):
    return [1 for f, _, x, y in rows if f / fps > since + 0.5 and area.buffer(-0.05).covers(Point(x, y))]


def test_each_place_closes_at_its_own_time(stand, tmp_path):  # noqa: F811
    """Cháy ở lối 1 lúc 10 giây, vật rơi xuống lối 2 lúc 25 giây: chỗ nào chỉ mất từ giờ của chỗ đó."""
    fire, fallen = Fire(*beside(stand, 1), 2, 3, at=10), Incident(2, 4, 5, at=25, led=False)
    r, notes, rows, fps = go(stand, tmp_path, [fire, fallen])
    seen = notes["incident"]
    assert not inside(rows, fps, fire_area(stand, fire), 10) and not inside(rows, fps, fallen_area(stand, fallen), 25)
    assert [1 for f, _, x, y in rows if 10 < f / fps < 25 and fallen_area(stand, fallen).covers(Point(x, y))]  # chưa rơi thì vẫn đi qua được
    assert [i["at"] for i in seen["items"]] == [10, 25] and [s["at"] for s in seen["stages"]] == [10, 25]
    assert sum(s["hit"] for s in seen["stages"]) == seen["hit"] and seen["rerouted"] > 0
    assert r.remaining == accounted(seen) == len(notes["stuck"]) == len(set(notes["stuck"]))


def test_order_of_the_list_does_not_matter(stand, tmp_path):  # noqa: F811
    both = [Fire(*beside(stand, 1), 2, 3, at=10), Fire(*beside(stand, 3), 3, 4, at=20)]
    runs = []
    for name, items in (("a", both), ("b", both[::-1])):
        (tmp_path / name).mkdir()
        r, _, rows, _ = go(stand, tmp_path / name, items)
        runs.append((r, [(f, x, y) for f, _, x, y in rows]))
    assert runs[0] == runs[1]


def test_a_new_way_that_is_lost_later_is_changed_again(stand):  # noqa: F811
    """Lối 2 cháy, người ngồi phía trên chỗ cháy sang lối 1. Lối 1 bị vật rơi chặn tiếp thì sang lối 3, không quay lại chỗ cháy."""
    items = [Fire(*beside(stand, 2), 3, 4, at=1), Incident(1, 3, 4, at=10, led=False)]
    guide = Several(to_place(stand, list(stand.exits), by_share(stand)), [part_of(stand, h) for h in items], row_levels(stand).tolist(), np.random.default_rng(1))
    x, y = stand.lanes[1] - 1.5, float(row_levels(stand)[5])
    first = guide({7: ((x, y), "2", ("loi-bac-2",))}, 1)
    assert first[7][2] == "1"
    assert guide({7: ((x - 1, y), "1", first[7][1])}, 10)[7][2] == "3"


def test_everything_blocked_means_everyone_left_is_counted(stand, tmp_path):  # noqa: F811
    r, notes, _, _ = go(stand, tmp_path, [Fire(*beside(stand, i), 1, 2, at=2.0 + i) for i in (1, 2, 3)])
    seen = notes["incident"]
    assert seen["cut_off"] > 0 and r.remaining == seen["hit"] + seen["cut_off"] == len(set(notes["stuck"]))


def test_lamps_turn_again_when_another_part_is_lost(tmp_path):
    stand = stand_from(well_spec(14))  # noqa: F811
    items = [Incident(1, 11, 13, at=5, delay=5), Incident(2, 6, 7, at=30, side="trai")]
    r, notes, rows, fps = go(stand, tmp_path, items)
    seen = notes["incident"]
    first, second = seen["stages"]
    assert seen["led"] and first["lit"] >= 20 and second["lit"] >= 45 and first["leds"] and second["leds"]
    assert all(not inside(rows, fps, fallen_area(stand, i), i.at) for i in items)
    assert r.remaining == seen["hit"] + seen["cut_off"]


def test_smoke_from_two_fires_adds_up(stand, tmp_path):  # noqa: F811
    def one(i, **air):
        return Fire(*beside(stand, i), 3, 4, at=5, air=Air((Level(0, reach=50, **air),)))
    worst = {}
    for name, items in (("mot", [one(1, co=3000), Fire(*beside(stand, 3), 3, 4, at=5)]), ("hai", [one(1, co=3000), one(3, co=3000)])):
        (tmp_path / name).mkdir()
        worst[name] = go(stand, tmp_path / name, items)[1]["incident"]["exposure"]["max_dose"]
    assert worst["hai"] > 1.5 * worst["mot"] > 0


FIRE = {"kind": "fire", "left": 1.0, "right": 3.0, "row_from": 1, "row_to": 2, "at": 20.0, "see": 10.0}
FALLEN = {"aisle": 2, "row_from": 2, "row_to": 2, "at": 30.0}


def test_saved_form():
    both = {"kind": "several", "items": [FIRE, FALLEN]}
    assert hazard(json.loads(json.dumps(both))).model_dump() == both and has_fallen(hazard(both))
    assert hazard(FIRE).model_dump() == FIRE and hazard(FALLEN).model_dump() == FALLEN  # một chỗ thì vẫn lưu như cũ
    assert not has_fallen(hazard({"kind": "several", "items": [FIRE, FIRE | {"left": 2.0}]}))
    for bad in ([FIRE], [FIRE] * 13, [FIRE, both]):
        with pytest.raises(ValidationError):
            hazard({"kind": "several", "items": bad})


def test_scenario_with_two_places_from_the_web(client, version):  # noqa: F811
    head = crowd(client, adult=30, older=4)
    items = [FALLEN | {"at": 5}, FALLEN | {"aisle": 1, "row_from": 3, "row_to": 3, "at": 12}]
    body = {"name": "Hai chỗ rơi", "headcount_id": head["id"] if isinstance(head, dict) else head.json()["id"], "incident": {"kind": "several", "items": items}}
    wrong = client.post(f"stand-versions/{version}/scenarios", json=body | {"incident": {"kind": "several", "items": [items[0], FALLEN | {"aisle": 9}]}})
    assert wrong.status_code == 422 and "Không có lối bậc" in wrong.text
    made = client.post(f"stand-versions/{version}/scenarios", json=body)
    assert made.status_code == 200, made.text
    run = wait(client, client.post(f"scenarios/{made.json()['id']}/runs", json={"mode": "led", "repeats": 1}).json()["id"])["runs"][0]
    seen = run["summary"]["incident"]
    assert run["status"] == "done" and len(seen["items"]) == 2 and run["remaining"] == accounted(seen)


def test_places_in_two_areas_of_the_tier(client, venue):  # noqa: F811
    fallen, fire = {"aisle": 2, "row_from": 3, "row_to": 4, "at": 8}, FIRE | {"left": 5.0, "right": 7.0, "row_from": 2, "row_to": 3, "at": 5}
    several = {"kind": "several", "items": [fallen, fire]}
    for where in ("B", ["B"], None):
        assert add(client, venue, where=where, incident=several).status_code == 422
    made = add(client, venue, where=["B", "A"], incident=several, led=True)
    assert made.status_code == 202, made.text
    done = finish(client, venue, made.json()["id"])
    run = done["runs"][0]
    seen = run["incident"]
    assert run["status"] == "done", run["error"]
    assert run["remaining"] == accounted(seen) and done["stuck"] == 0 and done["where"] == ["B", "A"]
    a, b = seen["by_area"]["A"], seen["by_area"]["B"]
    assert [i.get("kind") for i in a["items"]] == ["fire"] and [i.get("aisle") for i in b["items"]] == [2]
    assert len(a["stages"]) == len(b["stages"]) == len(seen["stages"]) and any(s["leds"] for s in b["stages"])

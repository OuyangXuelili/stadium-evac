"""Khoang xe lăn có lối phẳng riêng. Mặt bằng và vị trí khoang ở đây là giả định, chỉ để thử."""
from dataclasses import replace

import pytest

from evac.analysis import cameras
from evac.audience import by_share
from evac.layout.drawing import DrawingError, stand_from
from evac.incidents.fire import Fire
from evac.incidents.incident import Incident
from evac.simulate import run
from evac.analysis.viewer import analyse
from evac.layout.place import PlaceError
from evac.layout.wheelchair import filled, waiting
from stands.spec import Drawing

FEET = (3, 15)
BAY = {"left": 4.0, "right": 13.8, "rear": 0.6, "depth": 3.0, "lane": 4.2, "lane_width": 1.4, "wall": -5.0, "places": 4, "door": "1"}


def bay_spec(**bay):
    floor = [(0, -9), (18, -9), (18, -5)]
    for x in reversed(FEET):
        floor += [(x + 0.7, -5), (x + 0.7, 0), (x - 0.7, 0), (x - 0.7, -5)]
    return {"concourse": floor + [(0, -5)], "obstacles": [], "aisles": [(x - 0.6, x + 0.6, 6.4) for x in FEET],
            "seats": [(x + s * (0.85 + 0.5 * i), 0.4 + 0.8 * r) for r in range(8) for x in FEET for s in (-1, 1) for i in range(4)],
            "doors": [(x - 1, x + 1) for x in FEET], "bays": [BAY | bay]}


@pytest.fixture(scope="module")
def stand():
    return stand_from(bay_spec())


def test_seats_make_room_for_the_bay(stand):
    full = stand_from(bay_spec() | {"bays": []})
    assert len(full.seats) == 128 and 0 < len(stand.seats) < 128
    assert not any(4 < x < 13.8 and y < 3.6 for x, y in stand.seats)


def test_everyone_leaves_with_wheelchairs(stand, tmp_path):
    db, audience = tmp_path / "a.sqlite", by_share(stand, list(range(0, len(stand.seats), 2)))
    result, detail = run(stand, ["1", "2"], db, audience=audience), analyse(stand, db, ["1", "2"])
    assert result.remaining == 0 and result.evacuated == len(audience) + 4
    chairs = detail["groups"]["wheelchair"]
    assert chairs["people"] == 4 and chairs["remaining"] == 0


def test_slow_wheelchairs_take_longer(stand, tmp_path):
    audience = by_share(stand, [0, 1])
    last = [analyse(stand, db, ["1", "2"])["groups"]["wheelchair"]["total_time"] for v in (1.2, 0.5)
            if run(stand, ["1", "2"], db := tmp_path / f"{v}.sqlite", audience=audience, chair_speed=v).remaining == 0]
    assert len(last) == 2 and last[1] > last[0]


def test_shut_step_free_exit_keeps_chairs_waiting(stand, tmp_path):
    """KB-09: loi khong bac bi dong thi xe lan cho nhan vien tai khoang, khong tinh la da ra."""
    db, audience = tmp_path / "a.sqlite", by_share(stand, list(range(0, len(stand.seats), 3)))
    result = run(stand, ["2"], db, audience=audience)
    assert result.evacuated == len(audience) and "wheelchair" not in analyse(stand, db, ["2"])["groups"]
    assert waiting(stand, ["2"]) == 4 and waiting(stand, ["1", "2"]) == 0


def test_step_free_lane_has_its_own_camera(stand, tmp_path):
    """Loi phang mang ma rieng, so cua loi bac van dem dung khan gia di loi do."""
    db, audience = tmp_path / "a.sqlite", by_share(stand, list(range(0, len(stand.seats), 4)))
    run(stand, ["1", "2"], db, audience=audience)
    seen = analyse(stand, db, ["1", "2"])
    assert sum(seen["used"].values()) == len(audience) and seen["people"] == len(audience) + 4
    counts = {door: n[-1] for door, n in seen["cameras"]["real"].items()}
    assert counts == {**seen["used"], "XL1": 4}
    assert [c["id"] for c in cameras.place(stand)["cameras"] if c["kind"] == "count"] == ["D1", "XL1", "D2"]


def test_fire_leaves_chairs_on_their_own_lane(stand, tmp_path):
    left, _, right, _ = stand.aisles[1].bounds
    db, audience = tmp_path / "a.sqlite", by_share(stand, list(range(0, len(stand.seats), 2)))
    for what in (Fire(left, right, 3, 4, at=3), Incident(2, 3, 4, at=3, delay=0, follow=1.0)):
        run(stand, ["1", "2"], db, audience=audience, incident=what)
        chairs = analyse(stand, db, ["1", "2"])["groups"]["wheelchair"]
        assert chairs["people"] == 4 and chairs["remaining"] == 0 and chairs["switched"] == 0


def test_crowd_without_list_still_has_groups(stand, tmp_path):
    db = tmp_path / "a.sqlite"
    assert run(stand, ["1", "2"], db, people=20).evacuated == 24
    assert analyse(stand, db, ["1", "2"])["groups"]["wheelchair"]["people"] == 4


def test_only_the_wheelchairs_that_came_are_simulated(stand, tmp_path):
    """So xe theo ve, khong phai luc nao cung day khoang."""
    audience = by_share(stand, list(range(0, len(stand.seats), 4)))
    for came in (0, 3):
        result = run(stand, ["1", "2"], tmp_path / f"{came}.sqlite", audience=audience, chairs=came)
        assert result.evacuated == len(audience) + came and result.remaining == 0
    assert waiting(stand, ["2"], 3) == 3 and waiting(stand, ["1", "2"], 3) == 0
    with pytest.raises(PlaceError, match="4 chỗ"):
        run(stand, ["1", "2"], tmp_path / "c.sqlite", audience=audience, chairs=5)


def test_two_bays_fill_in_order(stand):
    two = replace(stand, bays=(stand.bays[0] | {"places": 2}, stand.bays[0] | {"places": 4}))
    assert [b["places"] for b in filled(two, 3)] == [2, 1] and [b["places"] for b in filled(two)] == [2, 4]


@pytest.mark.parametrize("bay, message", [({"places": 20}, "không đủ chỗ"), ({"door": "9"}, "không có trong mặt bằng"),
                                          ({"lane_width": 0.8}, "quá hẹp"), ({"left": 3.0}, "lối bậc")])
def test_bad_bays_are_refused(bay, message):
    with pytest.raises(DrawingError, match=message):
        stand_from(bay_spec(**bay))


def test_web_keeps_old_descriptions_unchanged():
    assert Drawing(**bay_spec()).model_dump()["bays"] == [BAY]
    saved = Drawing(**bay_spec()).model_dump(exclude={"source"})
    assert len(saved["seats"]) < len(bay_spec()["seats"]) and stand_from(saved).seats == saved["seats"]
    assert Drawing(**saved).model_dump(exclude={"source"}) == saved
    assert "bays" not in Drawing(**{k: v for k, v in bay_spec().items() if k != "bays"}).model_dump()

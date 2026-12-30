"""Vung chay: khong ai di qua sau luc chay, nguoi chua ra phai doi loi. Mat bang la gia dinh."""
import json

import pytest
from shapely import Point, Polygon

from evac.audience import by_share
from evac.layout.drawing import stand_from
from evac.movement.engine import overlaps
from evac.incidents.fire import Escape, Fire, aisles_hit, fire_area
from evac.layout.from_stand import to_place
from evac.analysis.hotspots import row_levels
from evac.incidents.incident import Incident
from evac.simulate import run
from evac.layout.stand import StandSpec, build_stand
from evac.analysis.viewer import analyse

from .test_incident import go, stand  # noqa: F401
from .test_stairwell import well_spec


def beside(stand, i, spread=0.0):  # noqa: F811
    left, _, right, _ = stand.aisles[i - 1].bounds
    return left - spread, right + spread


def test_nobody_crosses_the_fire(stand, tmp_path):  # noqa: F811
    fire = Fire(*beside(stand, 2, 0.6), 3, 4, at=20)
    r, notes, rows, fps = go(stand, tmp_path, fire)
    area = fire_area(stand, fire).buffer(-0.05)
    assert not [1 for f, _, x, y in rows if f / fps > fire.at + 0.5 and area.covers(Point(x, y))]
    seen = notes["incident"]
    assert seen["kind"] == "fire" and seen["aisles"] == [2] and seen["rerouted"] > 0
    assert r.remaining == seen["hit"] + seen["cut_off"]


def test_fire_between_aisles_splits_the_row(stand):  # noqa: F811
    """Chay giua hai loi bac: hang ngang bi cat, moi ben ra loi phia minh. Hang khac khong anh huong."""
    middle = (stand.aisles[0].bounds[2] + stand.aisles[1].bounds[0]) / 2
    fire = Fire(middle - 0.3, middle + 0.3, 3, 3, at=1)
    assert aisles_hit(stand, fire) == []
    escape, levels = Escape(stand, fire), row_levels(stand)
    y = float(levels[2])
    moves = escape({1: ((middle - 0.6, y), "2"), 2: ((middle + 0.6, y), "1"), 3: ((middle - 0.6, y), "1"), 4: ((middle - 0.6, float(levels[4])), "2")}, 1)
    assert {a: goal for a, (_, _, goal) in moves.items()} == {1: "1", 2: "2"}


def test_people_above_a_lost_aisle_use_the_rows_above(stand):  # noqa: F811
    escape, levels = Escape(stand, Fire(*beside(stand, 2), 2, 3, at=1)), row_levels(stand)
    row, ways = escape.ways(stand.lanes[1], float(levels[3]))
    assert row > escape.high and ways == [1, 3]
    assert 2 in escape.ways(stand.lanes[1], float(levels[0]))[1]  # duoi vung chay thi van xuong duoc


def test_groups_show_how_they_moved(stand, tmp_path):  # noqa: F811
    db = tmp_path / "k.sqlite"
    run(stand, list(stand.exits), db, audience=by_share(stand), incident=Fire(*beside(stand, 2), 1, 2, at=10))
    notes, groups = json.loads(db.with_suffix(".json").read_text()), analyse(stand, db, list(stand.exits))["groups"]
    assert sum(g["people"] for g in groups.values()) == len(stand.seats)
    assert sum(g["switched"] for g in groups.values()) == notes["incident"]["rerouted"] > 0
    assert all(g["speed"] > 0 and g["start"] >= 5 and g["apart"] <= g["paired"] <= g["people"] for g in groups.values())


@pytest.mark.parametrize("change, words", [({"row_to": 99}, "Hàng ghế"), ({"left": -50.0}, "nằm trong khán đài"), ({"right": 0.0}, "nằm trong khán đài")])
def test_bad_area_is_explained(stand, change, words):  # noqa: F811
    with pytest.raises(ValueError, match=words):
        fire_area(stand, Fire(**{"left": 1.0, "right": 2.0, "row_from": 1, "row_to": 2, "at": 1} | change))


def test_shared_concourse_is_refused():
    with pytest.raises(ValueError, match="hầm riêng"):
        fire_area(build_stand(StandSpec()), Fire(1.0, 2.0, 1, 2, 1))


def test_how_near_one_must_be_to_know(stand):  # noqa: F811
    """Đứng cách vùng cháy 7 m: mức 5 m thì chưa biết, mức mặc định 10 m thì đổi lối."""
    left, right = beside(stand, 2)
    who = {1: ((left - 7, row_levels(stand)[2]), "2")}
    assert not Escape(stand, Fire(left, right, 2, 4, at=1, see=5))(who, 2)
    assert Escape(stand, Fire(left, right, 2, 4, at=1))(who, 2)[1][2] != "2"


@pytest.mark.parametrize("fire", [Fire(5.65, 8, 6, 8, at=3), Fire(5.8, 7, 9, 10, at=3), Fire(3, 7, 11, 12, at=2), Fire(4, 6, 1, 2, at=2)])
def test_fire_beside_stairs_between_the_rows(fire, tmp_path):
    """Cau thang nam giua hang ghe: chay o loi phu, o cho re, o loi bac phia tren, o loi bac phia duoi."""
    stand = stand_from(well_spec())  # noqa: F811
    r = run(stand, ["1", "2"], tmp_path / "a.sqlite", react=False, audience=by_share(stand, list(range(0, len(stand.seats), 3))), incident=fire)
    notes = json.loads((tmp_path / "a.json").read_text())
    seen = notes["incident"]
    assert seen["rerouted"] > 0 and r.remaining == seen["hit"] + seen["cut_off"], (r, seen["hit"], seen["cut_off"], seen["rerouted"])


def test_new_way_starts_inside_the_lane():
    """Diem re phai nam trong loi, khong thi nguoi toi noi ma khong duoc tinh la da vao, roi dung yen."""
    stand = stand_from(well_spec())  # noqa: F811
    escape = Escape(stand, Fire(5.65, 8, 6, 8, at=1), to_place(stand, ["1", "2"], by_share(stand)))
    parts, moves = escape.detour.place.doan, escape({i: (p, "1", ("phai-1", "thang-1")) for i, p in enumerate(stand.seats)}, 1)
    assert len(moves) > 100
    for spot, way, door in moves.values():
        assert Polygon(parts[way[0]].vung).contains(Point(spot)) and way[-1] == f"thang-{door}"


def test_fire_touching_the_wall_keeps_the_stairs_open():
    stand = stand_from(well_spec())  # noqa: F811
    place = to_place(stand, ["1"], by_share(stand))
    assert not overlaps(Polygon(place.dich["1"].vung), fire_area(stand, Fire(5.7, 8, 6, 8, at=1)))
    assert overlaps(Polygon(place.dich["1"].vung), fire_area(stand, Fire(5.6, 8, 6, 8, at=1)))


def test_nobody_is_sent_to_a_shut_exit(stand, tmp_path):  # noqa: F811
    """Loi 2 chay, loi 1 dang dong: chi con loi 3, ke ca voi nguoi ngoi gan loi 1."""
    opened = [d for d in stand.exits if d != "1"]
    people = by_share(stand, list(range(0, len(stand.seats), 5)))
    for name, what in (("chay", Fire(*beside(stand, 2), 2, 3, at=2)), ("roi", Incident(2, 2, 3, at=2, delay=0, follow=1.0))):
        run(stand, opened, tmp_path / f"{name}.sqlite", react=False, audience=people, incident=what)
        notes = json.loads((tmp_path / f"{name}.json").read_text())
        assert notes["incident"]["rerouted"] > 0 and set(notes["goal"].values()) <= set(opened), name


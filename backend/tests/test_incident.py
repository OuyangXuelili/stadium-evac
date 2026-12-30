"""Vật rơi chặn một khoảng lối bậc và đèn LED chỉ đường vòng."""
import json
import sqlite3
from dataclasses import replace

import numpy as np
import pytest
from shapely import Point, box, unary_union

from evac.audience import by_share
from evac.analysis.hotspots import row_levels
from evac.incidents.incident import Guide, Incident, fallen_area, leds, power
from evac.simulate import run
from evac.layout.stand import Stand, StandSpec, build_stand


@pytest.fixture(scope="module")
def stand():
    """Ba lối bậc, mỗi lối một hầm riêng, hàng ghế nối liền từ đầu tới cuối."""
    s = build_stand(StandSpec(rows=6, aisles=3, seats_per_side=2, doors=3))
    rows = [box(0.3, y - 0.275, s.width - 0.3, y + 0.275) for y in row_levels(s)]
    halls = [box(a.bounds[0], -s.depth, a.bounds[2], 0.1) for a in s.aisles]
    ends = {str(i): box(a.bounds[0], -s.depth, a.bounds[2], -s.depth + 0.5) for i, a in enumerate(s.aisles, 1)}
    return replace(s, walkable=unary_union([*rows, *s.aisles, *halls]), exits=ends, tunnels=True)


def go(stand, tmp_path, inc, seed=1):
    db = tmp_path / "k.sqlite"
    r = run(stand, list(stand.exits), db, seed=seed, audience=by_share(stand), incident=inc)
    con = sqlite3.connect(db)
    rows = con.execute("select frame, id, pos_x, pos_y from trajectory_data").fetchall()
    fps = float(con.execute("select value from metadata where key='fps'").fetchone()[0])
    con.close()
    return r, json.loads(db.with_suffix(".json").read_text()), rows, fps


@pytest.mark.parametrize("led", [True, False])
def test_nobody_crosses_the_fallen_part(stand, tmp_path, led):
    inc = Incident(2, 3, 4, at=20, led=led, delay=5)
    r, notes, rows, fps = go(stand, tmp_path, inc)
    area = fallen_area(stand, inc).buffer(-0.05)
    assert not [1 for f, _, x, y in rows if f / fps > inc.at + 0.5 and area.covers(Point(x, y))]
    seen = notes["incident"]
    assert r.remaining == seen["hit"] + seen["cut_off"] and seen["rerouted"] > 0
    assert (seen["lit"] is not None) == led and bool(seen["leds"]) == led


def test_seats_past_the_last_aisle_are_cut_off(stand, tmp_path):
    """Ghế ngoài cùng, ngang chỗ rơi: hai đầu hàng đều không ra được. Phải báo, không được coi là đã thoát."""
    r, notes, _, _ = go(stand, tmp_path, Incident(3, 3, 4, at=1))
    assert notes["incident"]["cut_off"] == 4 and r.remaining >= 4


def test_led_never_points_at_the_blocked_part(stand):
    inc = Incident(2, 3, 4, at=0, delay=0, follow=1.0)
    guide = Guide(stand, inc, np.random.default_rng(1))
    people = {i: ((x, y), str(guide.cell(x)[0])) for i, (x, y) in enumerate(stand.seats)}
    moves = guide(people, 0)
    assert moves and all(goal != "2" or not guide.above(people[a][0][1]) for a, (_, _, goal) in moves.items())
    assert all(lamp["to"] != 2 for lamp in guide.report()["leds"] if lamp["shut"])


def test_more_people_obey_more_people_move(stand):
    people = {i: ((x, y), "2" if 5 < x < 9 else "1") for i, (x, y) in enumerate(stand.seats)}
    asked = [Guide(stand, Incident(2, 3, 4, at=0, delay=0, follow=f), np.random.default_rng(1)) for f in (0.0, 1.0)]
    assert len(asked[0](people, 0)) < len(asked[1](people, 0))


def test_bad_place_is_explained(stand):
    for wrong in (Incident(9, 1, 1, 0), Incident(1, 5, 4, 0), Incident(1, 1, 99, 0)):
        with pytest.raises(ValueError):
            fallen_area(stand, wrong)


def test_battery_adds_up(stand):
    p = power(len(leds(stand)))
    assert p["count"] == 3 * (1 + 2 * 2) and p["battery_wh"] == p["count"] * p["watt"] * p["hours"]


def test_debris_is_not_reported_as_a_queue(stand, tmp_path):
    """Người ở đúng chỗ vật rơi đếm ở mục vật rơi, không biến chỗ đó thành chỗ ùn."""
    from evac.analysis.viewer import analyse
    r, notes, _, _ = go(stand, tmp_path, Incident(2, 1, 6, at=30))
    assert notes["incident"]["hit"] > 0
    found = analyse(stand, tmp_path / "k.sqlite", list(stand.exits))
    assert sum(h["stuck"] for h in found["hotspots"]) == r.remaining - notes["incident"]["hit"]


def test_row_shut_at_its_end_is_left_from_the_other_end():
    """Hang ghe bi chan ngay dau hang thi chi ra duoc phia ben nay, du loi ben kia gan hon theo duong thang.
    Truoc 29/12 nguoi o day bi chi sang loi ben kia, phai vong len hang tren va di nguoc ca dong nguoi."""
    from evac.layout.drawing import stand_from
    from .test_tunnels import tunnel_spec
    stand = stand_from(tunnel_spec())
    levels, lanes = row_levels(stand), stand.lanes
    guide = Guide(stand, Incident(2, 1, 2, at=0, led=False), np.random.default_rng(1))
    for row in levels[:2]:
        for side, to in ((-1, 1), (1, 3)):
            x = lanes[1] + side * 1.2
            assert guide.beside(x, row) == [to]
            assert guide({7: ((x, row), "2")}, 1.0)[7] == ((lanes[to - 1], row), (f"loi-bac-{to}",), str(to))
            guide.moved.clear()
    assert guide.beside(lanes[1] + 1.2, levels[2]) == [1, 3]  # hang phia tren cho roi thi di ngang duoc ca hai phia

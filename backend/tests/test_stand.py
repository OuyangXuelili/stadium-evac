import sqlite3
from contextlib import closing

import numpy as np
import pytest
import shapely
from shapely import Point

from evac.simulate import run
from evac.layout.stand import StandSpec, build_stand


def test_seats_are_inside_and_counted():
    spec = StandSpec(rows=5, aisles=3, seats_per_side=4)
    stand = build_stand(spec)
    assert stand.walkable.geom_type == "Polygon" and stand.walkable.is_valid
    assert len(stand.seats) == 5 * 3 * 4 * 2
    assert all(stand.walkable.contains(Point(s).buffer(0.2)) for s in stand.seats)


def test_blocking_an_exit_is_slower(tmp_path):
    stand = build_stand(StandSpec(rows=3, aisles=2, doors=2, seats_per_side=3))
    both = run(stand, ["1", "2"], tmp_path / "a.sqlite")
    one = run(stand, ["1"], tmp_path / "b.sqlite")
    assert both.remaining == one.remaining == 0
    assert one.total_time > both.total_time


def test_enlarged_run_matches_plain_run(tmp_path):
    """Phong to mat bang chi de chay nhanh: ket qua va quy dao van theo met that."""
    stand = build_stand(StandSpec(rows=4, aisles=1, doors=1))
    plain, fast = tmp_path / "plain.sqlite", tmp_path / "fast.sqlite"
    a = run(stand, ["1"], plain, seed=3, scale=1)
    b = run(stand, ["1"], fast, seed=3)
    assert a.remaining == b.remaining == 0
    assert abs(a.total_time - b.total_time) <= 0.03 * a.total_time
    with closing(sqlite3.connect(fast)) as con:
        points = con.execute("select pos_x, pos_y from trajectory_data").fetchall()
        floor = shapely.from_wkt(con.execute("select wkt from geometry").fetchone()[0])
    assert floor.equals_exact(stand.walkable, 1e-6)
    assert shapely.contains_xy(stand.walkable.buffer(0.02), np.array(points)).all()
    assert np.array(points[:len(stand.seats)]) == pytest.approx(np.array(stand.seats), abs=0.05)

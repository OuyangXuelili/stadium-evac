from shapely import Point

from evac.simulate import run
from evac.stand import StandSpec, build_stand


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

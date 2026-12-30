"""Ghép nhiều khu thành một nơi. Mặt bằng ở đây là giả định, chỉ để thử."""
import json
from dataclasses import replace

import numpy as np
import pytest
from shapely import Point, Polygon

from evac.audience import by_share
from evac.movement.core import run
from evac.layout.drawing import stand_from
from evac.layout.from_stand import to_place
from evac.layout.join import Part, join
from evac.layout.place import PlaceError, from_dict
from evac.layout.stand import StandSpec, build_stand

from .test_stairwell import well_spec


def part(code, stand, x=0.0, y=0.0, turn=0, seats=None):
    return Part(code, to_place(stand, list(stand.exits), by_share(stand, seats)), x, y, turn)


@pytest.fixture(scope="module")
def three():
    """Hai khu có hành lang, giữa là khu có cầu thang riêng, quay 180 độ."""
    side, vip = build_stand(StandSpec(rows=12, aisles=2, seats_per_side=3, doors=2)), stand_from(well_spec())
    top, right = vip.aisles[0].bounds[3], side.width + vip.width
    parts = [part("A", side), part("VIP", vip, right, top, 180), part("B", side, right)]
    return parts, [(side.width, -side.depth, right, 0.0)]


def test_joined_floor_is_one_piece_and_keeps_everyone(three):
    parts, links = three
    whole = join(parts, links)
    assert len(whole.nguoi) == sum(len(p.place.nguoi) for p in parts)
    assert set(whole.dich) == {"A-1", "A-2", "VIP-1", "VIP-2", "B-1", "B-2"}
    (l, b, r, t), alone = links[0], sum(p.place.area.area for p in parts)
    assert whole.area.area == pytest.approx(alone + (r - l) * (t - b), rel=0.01)
    for goal in whole.dich.values():
        assert whole.area.buffer(0.01).covers(Polygon(goal.vung))
    assert json.dumps(from_dict(json.loads(json.dumps(whole.to_dict()))).to_dict()) == json.dumps(whole.to_dict())


def test_people_keep_their_own_way_and_companion(three):
    parts, links = three
    whole, first = join(parts, links), 0
    for p in parts:
        for i, old in enumerate(p.place.nguoi):
            new = whole.nguoi[first + i]
            assert new.dich == f"{p.code}-{old.dich}" and new.khu.startswith(p.code) and new.nhom == old.nhom and new.tre == old.tre
            assert Point(new.cho).distance(Point(p.at(old.cho))) < 0.001
            assert (new.di_cung is None) == (old.di_cung is None)
            if old.di_cung is not None:
                assert whole.nguoi[new.di_cung].cho == p.at(p.place.nguoi[old.di_cung].cho)
        first += len(p.place.nguoi)


def test_joined_floor_runs(three, tmp_path):
    parts, links = three
    few = [replace(p, place=replace(p.place, nguoi=[replace(q, di_cung=None) for q in p.place.nguoi[::40]])) for p in parts]
    assert run(join(few, links), tmp_path / "a.sqlite", np.random.default_rng(1), limit=200).remaining == 0


def test_wrong_layouts_are_refused(three):
    (a, vip, b), links = three
    with pytest.raises(PlaceError, match="trùng mã"):
        join([a, a], links)
    with pytest.raises(PlaceError, match="chồng lên nhau"):
        join([a, replace(b, x=1.0)], links)
    with pytest.raises(PlaceError, match="chưa liền nhau"):
        join([a, b])
    with pytest.raises(PlaceError, match="0 hoặc 180"):
        join([a, replace(b, turn=90)], links)
    other = replace(b, place=replace(b.place, thong_so=b.place.thong_so | {"moc": 1}))
    with pytest.raises(PlaceError, match="thông số khác nhau"):
        join([a, other], links)

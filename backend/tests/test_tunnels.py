"""Khan dai ma moi loi bac co duong ham rieng: doi loi ra phai di ngang hang ghe."""
from collections import Counter
from dataclasses import replace
from itertools import count

import numpy as np
import pytest

from evac.audience import aisle_of, draw_speeds, Person, by_share, seat_labels, split
from evac.layout.drawing import build_drawing
from evac.movement.engine import Crowd
from evac.layout.from_stand import to_place
from evac.simulate import run
from evac.analysis.viewer import analyse
from evac.layout.zones import crossing, exit_choices, nearest_plan, suggest_plan, zone_sizes

FEET = (3, 9, 15)
names = count()


def tunnel_spec(rows=3):
    floor = [(0, -7), (18, -7), (18, -5)]
    for x in reversed(FEET):
        floor += [(x + 0.7, -5), (x + 0.7, 0), (x - 0.7, 0), (x - 0.7, -5)]
    return {"concourse": floor + [(0, -5)], "obstacles": [], "aisles": [(x - 0.6, x + 0.6, rows * 0.8) for x in FEET],
            "seats": [(x + s * (0.75 + 0.5 * i), 0.4 + 0.8 * r) for r in range(rows) for x in FEET for s in (-1, 1) for i in range(5)],
            "doors": [(x - 1, x + 1) for x in FEET]}


@pytest.fixture(scope="module")
def stand():
    return build_drawing(tunnel_spec())


def simulate(stand, tmp_path, opened, **kw):
    db = tmp_path / f"{next(names)}.sqlite"  # Windows con giu file cu mot luc
    result = run(stand, opened, db, react=False, **kw)
    return result, analyse(stand, db, opened)


def test_shape_is_recognised(stand):
    assert stand.tunnels
    spec = tunnel_spec() | {"concourse": [(0, 0), (18, 0), (18, -7), (0, -7)]}
    assert not build_drawing(spec).tunnels  # mot hanh lang chung
    assert seat_labels(stand)[0] == (1, 1, 5) and max(seat_labels(stand)) == (3, 3, 10)


def test_plans_follow_the_rows(stand):
    assert len(zone_sizes(stand)) == 12
    assert nearest_plan(stand, ["2", "3"])["1-trai-duoi"] == "2"
    plan = suggest_plan(stand, ["1", "3"])
    assert plan["2-trai-duoi"] == "1" and plan["2-phai-duoi"] == "3" and not crossing(stand, plan)
    choices = exit_choices(stand, ["1", "3"])
    assert choices["1-trai-duoi"] == ["1"] and choices["2-trai-duoi"] == ["1", "3"] and choices["3-phai-tren"] == ["3"]
    assert crossing(stand, plan | {"2-trai-duoi": "3", "2-phai-duoi": "1"})


def test_blocked_tunnel_is_never_used(stand, tmp_path):
    result, detail = simulate(stand, tmp_path, ["1", "3"])
    assert result.remaining == 0 and detail["used"] == {"1": 45, "3": 45}
    walked = [(x, y) for frame in detail["frames"] for x, y, *_ in frame if 8 < x < 10 and y < -0.5]
    assert not walked


def test_groups_and_pairs(stand, tmp_path):
    people = by_share(stand)
    assert Counter(p.group for p in people) == split(90)
    needy = [p for p in people if p.group in ("child", "assisted")]
    by_seat = {p.seat: p for p in people}
    assert needy and all(by_seat[p.mate].group == "adult" and by_seat[p.mate].mate == p.seat for p in needy)
    result, detail = simulate(stand, tmp_path, ["1", "2", "3"], audience=people)
    assert result.remaining == 0
    assert sum(g["people"] for g in detail["groups"].values()) == 90
    assert max(g["total_time"] for g in detail["groups"].values()) <= result.total_time
    assert detail["pairs"]["count"] == len(needy) and detail["pairs"]["apart"] == 0


def test_pairs_in_a_crowd(tmp_path):
    """Đông người, nhiều cặp: đợi nhau không được làm tắc cả lối.

    Vẫn có cặp bị tách, nhưng phải dưới một phần tư. Trước khi người đi sau biết nép người lách theo thì là 21 trên 64 cặp."""
    crowded = build_drawing(tunnel_spec(rows=8))
    people = [Person(i, "adult", None) for i in range(len(crowded.seats))]
    spots = {seat: i for i, seat in enumerate(crowded.seats)}
    for (x, y), i in list(spots.items()):
        j = spots.get((x + 0.5, y))
        same = j is not None and aisle_of(crowded, x) == aisle_of(crowded, x + 0.5)  # hai lối khác nhau thì không đi cùng
        if same and i % 3 == 0 and people[i].mate is None and people[j].mate is None:
            people[i], people[j] = Person(i, "child", j), Person(j, "adult", i)
    result, detail = simulate(crowded, tmp_path, ["1", "2", "3"], audience=people)
    assert detail["pairs"]["count"] > 20
    assert detail["pairs"]["apart"] < detail["pairs"]["count"] / 4
    assert result.remaining == 0
    alone, _ = simulate(crowded, tmp_path, ["1", "2", "3"], audience=[replace(p, mate=None) for p in people])
    assert result.total_time < 1.15 * alone.total_time


def test_pair_across_two_zones_takes_one_exit(stand):
    """Chan loi 2: nua trai day sang loi 1, nua phai sang loi 3. Hai nguoi di cung ngoi hai ben lan ranh van ra mot loi."""
    left = max((i for i, (x, _) in enumerate(stand.seats) if 6 < x < 9), key=lambda i: stand.seats[i])
    right = min((i for i, (x, y) in enumerate(stand.seats) if x > 9 and y == stand.seats[left][1]), key=lambda i: stand.seats[i])
    plan = suggest_plan(stand, ["1", "3"])
    alone = [Person(left, "adult", None), Person(right, "adult", None)]
    pair = [Person(left, "adult", right), Person(right, "assisted", left)]
    assert [p.dich for p in to_place(stand, ["1", "3"], alone, plan).nguoi] == ["1", "3"]
    for people in (pair, pair[::-1]):
        place = to_place(stand, ["1", "3"], people, plan)
        assert len({p.dich for p in place.nguoi}) == 1 and [p.di_cung for p in place.nguoi] == [1, 0]


def test_group_speeds():
    rng = np.random.default_rng(1)
    mean = {g: draw_speeds([g] * 2000, rng).mean() for g in ("young", "adult", "older")}
    assert mean["young"] > mean["older"] and mean["adult"] > mean["older"]


@pytest.mark.parametrize("total", [1, 7, 120, 1400, 1454])
def test_split_adds_up(total):
    assert sum(split(total).values()) == total


def test_two_people_never_block_each_other_forever(stand, tmp_path, monkeypatch):
    """Hai người đứng hai bên miệng hàng ghế, cùng muốn vào: từng làm 380 người kẹt khi kín ghế, chặn lối 2."""
    face_to_face = replace(stand, seats=[(8.56, 0.94), (8.56, 1.46)])
    go = lambda: run(face_to_face, ["1"], tmp_path / f"{next(names)}.sqlite", react=False, stall=30)
    assert go().remaining == 0
    monkeypatch.setattr("evac.simulate.JAM_TIME", 1e9)
    assert go().remaining == 2  # bỏ quy tắc lách thì kẹt mãi


def test_next_in_line_slips_past_people_who_cannot_move(stand, tmp_path, monkeypatch):
    """Người đứng đầu đã nép mà vẫn vướng thì tới lượt người ngay sau lách: từng làm 305 trong 912 người đứng im dù phía trước trống."""
    behind, *still = (9.0, 1.9), (8.7, 1.4), (9.3, 1.4)  # hai người đứng yên chắn lối rộng 1,2 m
    three = replace(stand, seats=[behind, *still])
    speed = Crowd.set_speed
    first = {}

    def pinned(self, a, base, *rest):
        first.setdefault(id(self), a)
        speed(self, a, base if a == first[id(self)] else 0.0, *rest)
    monkeypatch.setattr(Crowd, "set_speed", pinned)
    result = run(three, ["2"], tmp_path / f"{next(names)}.sqlite", react=False, stall=60)
    assert result.evacuated == 1 and result.remaining == 2

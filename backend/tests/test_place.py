"""Nhận: khán đài giả định. Trả: kiểm tra định dạng chung, kết quả sau khi đọc lại JSON và chuyển động của khán giả."""
import json
from dataclasses import replace

import numpy as np
import pytest

from evac.audience import by_share
from evac.movement.core import run
from evac.layout.from_stand import to_place
from evac.layout.place import Dich, Diem, Doan, Nguoi, Place, PlaceError, check, from_dict
from evac.layout.stand import StandSpec, build_stand


@pytest.fixture(scope="module")
def stand():
    return build_stand(StandSpec(rows=3, aisles=2, seats_per_side=3, doors=2))


def test_stand_survives_the_common_format(stand, tmp_path):
    place = to_place(stand, ["1", "2"], by_share(stand))
    again = from_dict(json.loads(json.dumps(place.to_dict())))
    assert json.dumps(again.to_dict()) == json.dumps(place.to_dict())
    a, b = (run(p, tmp_path / f"{i}.sqlite", np.random.default_rng(1)) for i, p in enumerate((place, again)))
    assert a == b and a.remaining == 0


def test_later_wave_starts_later(stand, tmp_path):
    people = [replace(p, delay=40.0) for p in by_share(stand)]
    notes = []
    for i, crowd in enumerate((by_share(stand), people)):
        run(to_place(stand, ["1", "2"], crowd), tmp_path / f"{i}.sqlite", np.random.default_rng(1))
        notes.append(list(json.loads((tmp_path / f"{i}.json").read_text())["reaction"].values()))
    assert [b - a for a, b in zip(*notes)] == pytest.approx([40.0] * len(people))


def test_two_waves_farther_apart_than_stall(stand, tmp_path):
    place = to_place(stand, ["1", "2"], seats=[stand.seats[0], stand.seats[-1]])
    first, second = place.nguoi
    waves = replace(place, nguoi=[first, replace(second, tre=180.0)])
    done = run(waves, tmp_path / "waves.sqlite", np.random.default_rng(1), react=False, stall=90)
    assert done.evacuated == 2 and done.remaining == 0 and done.total_time > 180


def test_nobody_is_left_without_a_way_out(stand):
    place = to_place(stand, ["1", "2"], by_share(stand))
    with pytest.raises(PlaceError, match="không có đường ra"):
        check(replace(place, chan=["1"]))


@pytest.mark.parametrize("off", [0.0, 0.08])
def test_two_people_meeting_in_a_seat_row_get_past_each_other(stand, tmp_path, off):
    """Hàng ghế rộng vừa một người, hai người đi ngược chiều: một người phải nép vào cho người kia qua, không đứng nhìn nhau mãi."""
    wide = 0.52
    floor = [(0, 0), (2, 0), (2, 1), (8, 1), (8, 0), (10, 0), (10, 3), (8, 3), (8, 1 + wide), (2, 1 + wide), (2, 3), (0, 3)]
    mid = 1 + wide / 2
    ends = {"trai": (1.0, mid), "phai": (9.0, mid)}
    room = lambda x: [(x, 0), (x + 1.2, 0), (x + 1.2, 3), (x, 3)]  # noqa: E731
    goal = lambda x: [(x, 0.2), (x + 0.4, 0.2), (x + 0.4, 2.8), (x, 2.8)]  # noqa: E731
    place = Place("Hàng ghế", "thử", {"ngoai": floor, "lo": []},
                  {**{k: Diem(p) for k, p in ends.items()}, "ra-trai": Diem((0.3, mid), 0.3), "ra-phai": Diem((9.7, mid), 0.3)},
                  {"di-trai": Doan("trai", "ra-trai", 1.0, vung=room(0.6)), "di-phai": Doan("phai", "ra-phai", 1.0, vung=room(8.2))},
                  {"T": Dich("ra-trai", goal(0.0)), "P": Dich("ra-phai", goal(9.6))},
                  [Nguoi((6.0, mid + off), ends["trai"], "a", ["di-trai"], "T", toc_do=1.0, khoi_hanh=0.0),
                   Nguoi((4.0, mid - off), ends["phai"], "b", ["di-phai"], "P", toc_do=1.0, khoi_hanh=0.0)],
                  to_place(stand, ["1", "2"], by_share(stand)).thong_so)
    done = run(place, tmp_path / "a.sqlite", np.random.default_rng(1), limit=200)
    assert done.remaining == 0 and done.total_time < 60

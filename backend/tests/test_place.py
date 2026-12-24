"""Định dạng chung của lõi: khán đài đổi sang định dạng này, ghi ra JSON rồi đọc lại phải cho đúng kết quả."""
import json
from dataclasses import replace

import numpy as np
import pytest

from evac.audience import by_share
from evac.core import run
from evac.from_stand import to_place
from evac.place import PlaceError, check, from_dict
from evac.stand import StandSpec, build_stand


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


def test_nobody_is_left_without_a_way_out(stand):
    place = to_place(stand, ["1", "2"], by_share(stand))
    with pytest.raises(PlaceError, match="không có đường ra"):
        check(replace(place, chan=["1"]))

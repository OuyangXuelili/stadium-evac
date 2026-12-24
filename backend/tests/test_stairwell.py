"""Khán đài có cầu thang đi xuống nằm giữa hàng ghế. Mặt bằng ở đây là giả định, chỉ để thử."""
import json

import pytest
from pydantic import TypeAdapter, ValidationError

from evac import cameras
from evac.audience import by_share
from evac.drawing import DrawingError, stand_from
from evac.from_stand import to_place
from evac.incident import Incident
from evac.place import check
from evac.simulate import run
from evac.stairwell import spans, wells_from
from evac.viewer import analyse
from db import migrate
from scripts.load_stand import load
from services.simulation import AnySpec, describe_layout


def well_spec(rows=12):
    stairs = [{"x": x, "aisle": 1.2, "width": 1.4, "side": 0.9, "mouth": 2.7, "wall": 3.4, "back": 7.0, "landing": 8.0} for x in (5, 15)]
    spec = {"width": 20, "top": rows * 0.8 + 0.4, "row_clear": 0.55, "stairs": stairs, "seats": []}
    for r in range(rows):
        y = 0.4 + 0.8 * r
        for a, b in spans(wells_from(spec), 20, y):
            n = int((b - a - 0.5) / 0.6) + 1
            spec["seats"] += [(round(a + 0.25 + 0.6 * i, 3), round(y, 3)) for i in range(n)]
    return spec


@pytest.fixture(scope="module")
def stand():
    return stand_from(well_spec())


@pytest.mark.parametrize("opened", [["1", "2"], ["1"], ["2"]])
def test_every_seat_has_a_way_out(stand, opened):
    place = to_place(stand, opened, by_share(stand))
    check(place)
    assert len(place.nguoi) == len(stand.seats) and {p.dich for p in place.nguoi} == set(opened)
    assert all(p.duong[-1] == f"thang-{p.dich}" for p in place.nguoi)


@pytest.mark.parametrize("opened", [["1", "2"], ["2"]])
def test_people_leave_by_the_open_stairs(stand, tmp_path, opened):
    audience = by_share(stand, list(range(0, len(stand.seats), 4)))
    result = run(stand, opened, tmp_path / "a.sqlite", react=False, audience=audience)
    detail = analyse(stand, tmp_path / "a.sqlite", opened)
    assert result.remaining == 0 and sum(detail["used"].values()) == len(audience)
    assert detail["cameras"]["total"] == len(audience)  # ai ra cũng đi qua vạch đếm
    shut = {"1", "2"} - set(opened)
    assert not any(abs(x - stand.wells[int(d) - 1].x) < 0.7 and 3.6 < y < 7 for d in shut for f in detail["frames"] for x, y, *_ in f)


def test_web_reads_the_description(stand):
    spec = TypeAdapter(AnySpec).validate_python(well_spec() | {"source": "thử"})
    layout = describe_layout(spec.build(), spec.door_names())
    assert spec.door_names() == ["1", "2"] and sum(layout["zones"].values()) == len(stand.seats)
    assert cameras.place(stand)["count"] == 2


def test_bad_descriptions_are_refused():
    spec = well_spec()
    with pytest.raises(DrawingError, match="lối đi"):
        stand_from(spec | {"seats": [*spec["seats"], (5, 0.4)]})
    with pytest.raises(DrawingError, match="hẹp hơn"):
        stand_from(spec | {"stairs": [spec["stairs"][0] | {"side": 0.5}]})
    with pytest.raises(ValidationError, match="thứ tự"):
        TypeAdapter(AnySpec).validate_python(spec | {"stairs": [spec["stairs"][0] | {"back": 4}]})


def test_fallen_object_is_not_supported_yet(stand, tmp_path):
    with pytest.raises(ValueError, match="cầu thang giữa hàng ghế"):
        run(stand, ["1", "2"], tmp_path / "a.sqlite", incident=Incident(aisle=1, row_from=1, row_to=2, at=5))


def test_load_stand_accepts_the_description(tmp_path):
    (tmp_path / "mat-bang.json").write_text(json.dumps(well_spec()), encoding="utf-8")
    config = tmp_path / "khu.json"
    areas = [{"name": "Khu giữa", "class": "vip", "blocks": [1, 2], "doors": ["1", "2"]}]
    config.write_text(json.dumps({"venue": "Sân thử", "name": "Khu có cầu thang", "drawing": "mat-bang.json", "facts": {"limit": 480},
                                  "areas": areas, "default": False}), encoding="utf-8")
    migrate()
    first = load(config)
    assert first["new_version"] and first["seats"] == len(well_spec()["seats"]) and not load(config)["new_version"]

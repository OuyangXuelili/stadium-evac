"""Nhận: khán đài giả định có cầu thang giữa hàng ghế. Trả: kiểm tra mặt bằng, đường đi và tốc độ trên bậc."""
import json

import pytest
from pydantic import TypeAdapter, ValidationError

from evac.analysis import cameras
from evac.audience import by_share
from evac.movement.core import DT, RADIUS, TIME_GAP, WALL_PUSH, Floor
from evac.layout.drawing import DrawingError, stand_from
from evac.movement.engine import Crowd
from evac.layout.from_stand import to_place
from evac.layout.place import Nguoi, check
from evac.simulate import run
from evac.layout.stairwell import spans, wells_from
from evac.analysis.viewer import analyse
from evac.movement.walkers import Walkers
from db import migrate
from scripts.load_stand import load
from stands.spec import AnySpec
from stands.layout import describe_layout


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


def test_opposite_directions_on_the_same_steps(stand):
    place = to_place(stand, ["1", "2"])
    w = Walkers(place, Crowd(place.area, DT), RADIUS)
    x = stand.wells[0].beside(-1)
    for y, path, door in [(5.0, ["tren-1", "trai-1", "thang-1"], "1"),
                          (6.0, ["trai-len-1", "ngang-1-2", "trai-2", "thang-2"], "2")]:
        w.add(Nguoi((x, y), (x, y), "a", path, door, "adult"), 1.0, 0.0, TIME_GAP, WALL_PUSH)
    down, up = w.ids
    w.entering.clear()
    w.step[down] = 1
    Floor(w, False).update()
    group = place.thong_so["nhom"]["adult"]
    assert w.slow[down] == group["toc_do_bac"]["xuong"] / group["toc_do"][0]
    assert w.slow[up] == group["toc_do_bac"]["len"] / group["toc_do"][0]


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


def test_load_stand_accepts_the_description(tmp_path):
    (tmp_path / "mat-bang.json").write_text(json.dumps(well_spec()), encoding="utf-8")
    config = tmp_path / "khu.json"
    areas = [{"name": "Khu giữa", "class": "vip", "blocks": [1, 2], "doors": ["1", "2"]}]
    config.write_text(json.dumps({"venue": "Sân thử", "name": "Khu có cầu thang", "drawing": "mat-bang.json", "facts": {"limit": 480},
                                  "areas": areas, "default": False}), encoding="utf-8")
    migrate()
    first = load(config)
    assert first["new_version"] and first["seats"] == len(well_spec()["seats"]) and not load(config)["new_version"]

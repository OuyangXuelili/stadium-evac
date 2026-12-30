"""Du lieu dat len ban 3D phai dung cho tren mat bang. Mat bang o day la gia dinh, chi de thu."""
import shutil

import pytest

from evac.layout.drawing import stand_from
from evac.layout.stand import StandSpec, build_stand
from scripts import measure_offset
from scripts.measure_offset import DRAW, measure

from .test_stairwell import well_spec

ROUNDED = 0.0071  # vi tri gui len web lam tron toi cm nen lech nhieu nhat 5 mm moi chieu
pytestmark = pytest.mark.skipif(not shutil.which("node") or not (DRAW.parents[1] / "node_modules").is_dir(), reason="can Node va thu vien cua giao dien")


def areas():
    side = build_stand(StandSpec(rows=6, aisles=2, seats_per_side=3, doors=2))
    return [("A", side, {"x": 3.5, "y": -1.25, "turn": 0}, 25.0), ("VIP", stand_from(well_spec()), {"x": 60.0, "y": 9.0, "turn": 180}, -20.0)]


def test_plan_engine_and_3d_agree():
    for row in measure(areas()):
        assert max(row["join"], row["engine"], row["seats_3d"], row["exits_3d"]) < 0.001, row
        assert row["people_3d"] < ROUNDED, row


def test_a_misplaced_area_is_noticed(monkeypatch):
    draw = measure_offset.draw
    monkeypatch.setattr(measure_offset, "draw", lambda asked: draw([a | {"place": a["place"] | {"x": a["place"]["x"] + 0.5}} for a in asked]))
    assert all(row["seats_3d"] == pytest.approx(0.5, abs=0.001) and row["exits_3d"] == pytest.approx(0.5, abs=0.001) for row in measure(areas()))

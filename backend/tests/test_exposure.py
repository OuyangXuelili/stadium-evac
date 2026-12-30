"""Khoi, khi doc, nhiet: cong thuc dung nhu tai lieu, va chi tinh khi co so nguoi dung nhap. Moi so o day la gia dinh de thu."""
import json
import math

import pytest
from pydantic import ValidationError

from evac.incidents.exposure import Air, Level, dose_rate, radiation, sight, slowdown
from evac.incidents.fire import Fire
from scenarios.situation import Fire as FireInput, hazard

from .test_fire import beside
from .test_incident import go, stand  # noqa: F401

CLEAR = {"kind": "fire", "left": 1.0, "right": 3.0, "row_from": 1, "row_to": 2, "at": 20.0, "see": 10.0}


def test_formulas_match_the_sources():
    assert slowdown(0) == 1 and slowdown(5) == pytest.approx((0.706 - 0.057 * 5) / 0.706)
    assert slowdown(50) == 0.1  # khong cham hon 0,1 lan
    assert sight(0.1 * math.log(10)) == pytest.approx(10)
    # Engineers Australia trang 15: khoang 27.000 ppm.phut CO thi guc, tuc 2.700 ppm trong 10 phut
    assert 600 * dose_rate(Level(0, co=2700)) == pytest.approx(1, abs=0.1)
    assert dose_rate(Level(0, o2=20.9)) == 0 < dose_rate(Level(0, o2=12)) < dose_rate(Level(0, o2=8))
    assert radiation(4000, 0.35, 6.676) == pytest.approx(2.5, abs=0.01)
    assert Air((Level(0, power=4000),), 0.35).pain_reach(1) == pytest.approx(6.68, abs=0.01)


def test_smoke_slows_people_and_no_numbers_means_no_change(stand, tmp_path):  # noqa: F811
    where = (*beside(stand, 2), 3, 4)
    for name in "abc":
        (tmp_path / name).mkdir()
    plain, _, rows, _ = go(stand, tmp_path / "a", Fire(*where, at=5))
    # moc bat dau sau khi moi nguoi da ra: khong duoc doi gi
    late, _, same, _ = go(stand, tmp_path / "b", Fire(*where, at=5, air=Air((Level(900, reach=50, smoke=6),))))
    # ma nguoi cua JuPedSim dem tiep giua cac luot nen chi so khung hinh va cho dung
    assert [(f, x, y) for f, _, x, y in rows] == [(f, x, y) for f, _, x, y in same] and late == plain
    slow, notes, _, _ = go(stand, tmp_path / "c", Fire(*where, at=5, air=Air((Level(0, reach=50, smoke=6),))))
    seen = notes["incident"]["exposure"]
    assert slow.total_time > plain.total_time + 5 and seen["in_smoke"] == seen["dim"] > 0 == seen["down"]


def test_people_who_cannot_walk_are_counted_and_do_not_block(stand, tmp_path):  # noqa: F811
    air = Air((Level(0, power=4000, reach=3, co=60_000), Level(60, reach=0)), 0.35)
    r, notes, _, _ = go(stand, tmp_path, Fire(*beside(stand, 2), 3, 4, at=5, air=air))
    seen = notes["incident"]
    down = seen["exposure"]["down"]
    assert down > 0 and seen["exposure"]["hot"] > 0 and seen["exposure"]["max_dose"] >= 1
    assert r.remaining == seen["hit"] + seen["cut_off"] + down == len(notes["stuck"]) == len(set(notes["stuck"]))


def test_numbers_must_come_from_the_user():
    assert hazard(CLEAR).model_dump() == CLEAR  # khong nhap thi khong co truong nao them, ma bam cu giu nguyen
    assert hazard(CLEAR).for_engine().air is None
    good = {"source": "FDS chay thu", "levels": [{"at": 0, "reach": 5, "smoke": 1}, {"at": 30, "reach": 9, "smoke": 2}]}
    kept = json.loads(json.dumps(FireInput(**CLEAR, air=good).model_dump()))
    assert hazard(kept).for_engine().air.levels[1].smoke == 2
    for bad in ({"levels": good["levels"]}, good | {"levels": []}, good | {"levels": good["levels"][::-1]}, good | {"levels": [{"at": 0, "smoke": 1}]},
                good | {"levels": [{"at": 0, "power": 100}]}, good | {"levels": [{"at": 0}]}, good | {"levels": [{"at": 0, "reach": 1, "co2": 5}]}):
        with pytest.raises(ValidationError):
            FireInput(**CLEAR, air=bad)

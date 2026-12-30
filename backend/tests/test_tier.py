"""Nhiều khu của cùng một sân đặt chung một hệ tọa độ. Mặt bằng ở đây là giả định, chỉ để thử."""
import json
import uuid

import pytest

from db import Option, Run, Scenario, session
from scripts.load_stand import load
from runs.request import CORE

from .test_api import client, engineer  # noqa: F401
from .test_stairwell import well_spec


@pytest.fixture(scope="module")
def areas(client, tmp_path_factory):  # noqa: F811
    folder, venue = tmp_path_factory.mktemp("tier"), uuid.uuid4().hex
    (folder / "a.json").write_text(json.dumps(well_spec()), encoding="utf-8")

    def add(name, place, venue=venue):
        config = folder / "khu.json"
        config.write_text(json.dumps({"venue": venue, "name": name, "drawing": "a.json", "default": False,
                                      "facts": {"limit": 360} | ({"place": place} if place else {})}), encoding="utf-8")
        return load(config)["stand"]
    return {"b": add("Khu B", {"code": "B", "x": 20, "y": 0, "turn": 0}), "vip": add("Khu VIP", {"code": "VIP", "x": 20, "y": 10, "turn": 180}),
            "none": add("Khu chưa đặt chỗ", None), "other": add("Khu sân khác", {"code": "A", "x": 0, "y": 0, "turn": 0}, "Sân khác")}


def add_run(stand, core=CORE, blocked=(), seeds=(1,), mode="nearest", status="done", short=0):
    from db import Stand
    with session() as s:
        item = s.get(Stand, stand)
        people = len(well_spec()["seats"]) - short
        scenario = Scenario(organization_id=item.organization_id, version_id=item.current_id, name="Thử", blocked=list(blocked), people=people)
        s.add(scenario)
        s.flush()
        option = Option(id=uuid.uuid4().hex, organization_id=item.organization_id, scenario_id=scenario.id, people=people,
                        request={"blocked": list(blocked), "people": people, "mode": mode, "plan": None})
        option.runs = [Run(id=uuid.uuid4().hex, seed=i, engine_version=core, status=status, remaining=0, sim_time=100 + i,
                           summary={"total_time": 100 + i} if status == "done" else None) for i in seeds]
        s.add(option)
        s.commit()
        return scenario.id


def tier(client, stand):  # noqa: F811
    r = client.get("product/tier", headers={"x-stand": stand})
    assert r.status_code == 200, r.text
    return {a["id"]: a for a in r.json()["areas"]}


def test_only_placed_areas_of_the_same_venue(client, areas):  # noqa: F811
    found = tier(client, areas["b"])
    assert set(found) == {areas["b"], areas["vip"]}
    vip = found[areas["vip"]]
    assert vip["facts"]["place"]["turn"] == 180 and vip["replay"] is None
    assert [w["x"] for w in vip["layout"]["wells"]] == [5, 15] and vip["layout"]["wells"][0]["back"] == 7


def test_replay_is_a_full_house_on_the_current_core(client, areas):  # noqa: F811
    b = areas["b"]
    add_run(b, blocked=["1"], seeds=range(1, 9))
    add_run(b, mode="plan", seeds=range(1, 9))
    add_run(b, status="canceled", seeds=range(1, 9))  # chưa có kết quả; để "queued" thì hàng đợi chạy thật, bài sau phải chờ
    add_run(b, short=4, seeds=range(1, 9))
    assert tier(client, b)[b]["replay"] is None
    old = add_run(b, core="cũ", seeds=range(1, 6))
    assert tier(client, b)[b]["replay"]["scenario_id"] == old and tier(client, b)[b]["replay"]["old_core"]
    new = add_run(b, seeds=(1, 2))
    replay = tier(client, b)[b]["replay"]
    assert replay["scenario_id"] == new and not replay["old_core"] and [r["total_time"] for r in replay["runs"]] == [101, 102]
    assert tier(client, b)[areas["vip"]]["replay"] is None


def test_each_area_has_cameras_and_dead_spots(client, areas):  # noqa: F811
    b, spot = areas["b"], {"place": "loi1", "wait": 9.0, "queue": 40, "lasting": 90.0, "stuck": 0, "flow": 1.5, "last": 95.0, "at": [5.0, 1.0]}
    assert tier(client, b)[b]["cameras"]["count"] > 0
    key = add_run(b, seeds=(1, 2, 3))
    assert tier(client, b)[b]["replay"]["hotspots"] is None  # lượt không ghi chỗ ùn thì nói là không có, không coi là thông thoáng
    with session() as s:
        for run in s.query(Run).join(Option).filter(Option.scenario_id == key):
            run.summary = run.summary | {"hotspots": [spot]}
        s.commit()
    found = tier(client, b)[b]["replay"]
    assert found["scenario_id"] == key and [(h["place"], h["dead"], h["runs"]) for h in found["hotspots"]] == [("loi1", True, 3)]


def test_login_is_required(client, areas):  # noqa: F811
    client.cookies.clear()
    assert client.get("product/tier").status_code == 401


def test_areas_are_listed_along_the_stand_and_can_be_renamed(client, areas, tmp_path):  # noqa: F811
    names = [s["name"] for s in client.get("product", headers={"x-stand": areas["b"]}).json()["stands"]]
    assert names.index("Khu VIP") < names.index("Khu B") < names.index("Khu chưa đặt chỗ")
    (tmp_path / "a.json").write_text(json.dumps(well_spec()), encoding="utf-8")
    config = {"venue": "Sân khác", "name": "Khu A (phía Nam)", "old_names": ["Khu sân khác"], "drawing": "a.json", "default": False,
              "facts": {"limit": 360, "place": {"code": "A", "x": 0, "y": 0, "turn": 0}}}
    (tmp_path / "khu.json").write_text(json.dumps(config), encoding="utf-8")
    done = load(tmp_path / "khu.json")
    assert done["stand"] == areas["other"] and not done["new_version"]

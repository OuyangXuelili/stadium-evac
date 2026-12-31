"""Nhận: hai khu giả định nối bằng hành lang. Trả: kiểm tra lượt chạy cả tầng qua hàng đợi."""
import json
import uuid

import numpy as np
import pytest
from shapely import Point, Polygon

from db import Option, Scenario, session
from evac.analysis.tier_view import area_at, to_local
from scripts import load_stand
from stands.spec import Drawing
from runs.tier import closure_of, joined
from workflow import Workflow

from .test_api import client, engineer, wait  # noqa: F401
from .test_five import desk
from .test_wheelchair import bay_spec


@pytest.fixture(scope="module")
def venue(client, tmp_path_factory):  # noqa: F811
    spec = bay_spec() | {"bays": [], "seats": [(3.85 + 0.6 * i, 0.4 + 0.8 * r) for r in range(6) for i in range(18)]}
    return load_tier(tmp_path_factory.mktemp("tang"), {"A": spec, "B": spec})["B"]


def load_tier(folder, specs):
    name, headers = uuid.uuid4().hex, {}
    link = [{"left": 18.0, "near": -9.0, "right": 20.0, "far": -5.0, "source": "thử"}]
    for code, x, links in (("A", 0.0, link), ("B", 20.0, [])):
        spec = Drawing(**specs[code], source="thử").model_dump(mode="json")
        (folder / "khu.json").write_text(json.dumps({"venue": name, "name": f"Khu {code} {name}", "drawing": "a.json", "default": False,
                                                     "facts": {"limit": 480, "place": {"code": code, "x": x, "y": 0.0, "turn": 0}, "links": links}}), encoding="utf-8")
        with pytest.MonkeyPatch.context() as m:  # mặt bằng thử khai bằng số, không có file DXF
            m.setattr(load_stand, "read_spec", lambda *_: spec)
            home = load_stand.load(folder / "khu.json")["stand"]
        headers[code] = {"headers": {"x-stand": home}}
    return headers


def add(client, venue, **body):  # noqa: F811
    return client.post("product/tier/options", json={"name": "Thử", "share": 0.4} | body, **venue)


def finish(client, venue, key):  # noqa: F811
    run = next(o for o in client.get("product/tier/options", **venue).json() if o["id"] == key)["runs"][0]
    if run["status"] in ("queued", "running"):
        wait(client, key)
    return next(o for o in client.get("product/tier/options", **venue).json() if o["id"] == key)


def test_shut_exits_send_people_to_the_other_area(client, venue):  # noqa: F811
    made = add(client, venue, shut=["A-1", "A-2"])
    assert made.status_code == 202, made.text
    done = finish(client, venue, made.json()["id"])
    run, a, b = done["runs"][0], done["areas"]["A"], done["areas"]["B"]
    assert run["status"] == "done" and run["remaining"] == 0 and done["stuck"] == 0
    assert a["to_other"] == a["people"] > 0 and b["to_other"] == 0 and done["exits"]["A-1"] == 0
    assert not done["old_core"] and not done["stale"] and set(done["hotspots"]) == {"A", "B"}
    film = client.get(f"runs/{run['id']}/frames", **venue).json()
    assert set(film["areas"]) == {"A", "B"}
    assert sum(len(f[0]) for f in film["areas"].values()) == done["people"]
    middle = len(film["areas"]["A"]) // 2  # người khu A đã sang khu B thì chiếu ở khu B, bằng tọa độ của khu B
    assert len(film["areas"]["B"][middle]) > 0 and all(-2 <= x <= 18.5 for f in film["areas"]["B"] for x, *_ in f)  # hành lang nối dài 2 m tính cho khu gần hơn


def test_new_label_keeps_the_input(client, venue):  # noqa: F811
    """Đổi tên hiện ra bằng label: API trả tên mới, đầu vào vẫn khớp mã băm nên còn chạy thêm được."""
    key = finish(client, venue, add(client, venue, name="KB-11, thử").json()["id"])["id"]
    with desk() as w:
        w = Workflow(w.s, w.actor, venue["headers"]["x-stand"])
        option = w.s.get(Option, key)
        option.request = option.request | {"label": "KB-01, thử"}
        w.s.flush()
        shown = w.tier_option(option)
        assert shown["name"] == "KB-01, thử" and "label" not in shown and w.tier_job(option)["name"] == "KB-11, thử"


def test_fallen_object_with_signs(client, venue):  # noqa: F811
    fallen = {"aisle": 2, "row_from": 3, "row_to": 4, "at": 8}
    done = finish(client, venue, add(client, venue, where="B", incident=fallen, led=True).json()["id"])
    seen = done["runs"][0]["incident"]
    assert done["runs"][0]["remaining"] == seen["hit"] + seen["cut_off"] and seen["rerouted"] > 0 and seen["lit"] >= 23 and done["stuck"] == 0
    place, here = seen["by_area"]["B"], seen["by_area"]["A"]
    assert Polygon(place["area"]).bounds[1] > 1 and here["area"] == []  # vùng bị chặn chỉ nằm ở khu B, theo tọa độ khu B
    assert place["leds"] and all(-0.5 <= lamp["at"][0] <= 18.5 for lamp in place["leds"])
    turned = [lamp for lamp in place["leds"] if lamp["shut"] and lamp["to"] != "B-2"]
    assert turned and not any(Polygon(place["area"]).buffer(-0.05).contains(Point(lamp["at"])) for lamp in turned)


@pytest.mark.parametrize("riders_a, walkers_b", [(2, 1), (6, 0)])
def test_ticket_pairs_in_another_venue(client, venue, tmp_path, riders_a, walkers_b):  # noqa: F811
    """Sân mặc định thuộc lượt khác. Khu A có khoang, khu B không có khoang."""
    areas = load_tier(tmp_path, {"A": bay_spec(), "B": bay_spec() | {"bays": []}})
    heads = {}
    for code, riders in (("A", riders_a), ("B", 1)):
        lines = ["ticket_id,block,row,seat_number,age_group,support,companion_ticket_id"]
        if code == "A" or walkers_b:
            lines.append("A,1,1,1,adult,,")
        for i in range(riders):
            lines += [f"X{i},1,{i + 2},1,adult,wheelchair,K{i}", f"K{i},1,{i + 2},2,adult,,"]
        head = client.post("headcounts", data={"name": code, "source": "files"},
                           files={"tickets": ("ve.csv", "\n".join(lines), "text/csv")}, **areas[code])
        assert head.status_code == 200, head.text
        heads[code] = head.json()["id"]
    made = add(client, areas["B"], share=1, headcounts=heads)
    assert made.status_code == 202, made.text
    done = finish(client, areas["B"], made.json()["id"])
    run = done["runs"][0]
    assert run["status"] == "done", run["error"]
    moving = min(riders_a, 4)
    assert run["remaining"] == 0 and run["chairs_waiting"] == 1 + riders_a - moving
    # Mỗi xe và người đi kèm chuyển động cùng một khối.
    assert done["areas"]["A"]["people"] == 1 + moving and done["areas"]["B"]["people"] == walkers_b
    assert done["exits"]["A-xe-lan-1"] == moving


@pytest.mark.parametrize("body, code, words", [
    ({"shut": ["A-1", "A-2", "B-1", "B-2"]}, 409, "ít nhất một lối"), ({"shut": ["C-1"]}, 422, "Không có lối ra"),
    ({"where": "C", "incident": {"aisle": 1, "row_from": 1, "row_to": 1}}, 409, "không thuộc tầng"),
    ({"where": "A", "incident": {"aisle": 9, "row_from": 1, "row_to": 1}}, 422, "Không có lối bậc"),
    ({"incident": {"aisle": 1, "row_from": 1, "row_to": 1}}, 422, "khu nào"), ({"led": True}, 422, "vật rơi")])
def test_bad_requests_are_explained(client, venue, body, code, words):  # noqa: F811
    r = add(client, venue, **body)
    assert r.status_code == code and words in r.text


def test_cancel_and_other_kinds_of_options(client, venue):  # noqa: F811
    key = add(client, venue, repeats=3).json()["id"]
    left = client.post(f"product/tier/options/{key}/cancel", **venue)
    assert left.status_code == 200 and {r["status"] for r in left.json()["runs"]} <= {"canceled", "done"}
    with session() as s:
        org = s.get(Option, key).organization_id
        plain = Option(id=uuid.uuid4().hex, organization_id=org, people=1, request={"blocked": [], "mode": "nearest"})
        s.add(plain)
        s.commit()
        assert not s.query(Scenario).filter_by(id=key).all()
        other = plain.id
    assert client.post(f"product/tier/options/{other}/cancel", **venue).status_code == 409


def test_blocked_part_lands_in_the_right_place():
    """Khu quay 180 độ: vùng bị chặn và người đều phải về đúng chỗ trên mặt bằng riêng."""
    spec = bay_spec() | {"bays": []}
    areas = [{"code": c, "x": x, "y": y, "turn": t, "limit": 480, "spec": spec, "audience": None} for c, x, y, t in (("A", 0.0, 0.0, 0), ("B", 38.0, 0.0, 0))]
    areas[1] |= {"x": 38.0 + 18.0, "turn": 180, "y": -14.0}
    request = {"tier": {"areas": areas, "links": [[18.0, -9.0, 38.0, -5.0]]}, "where": "B", "led": False, "incident": {"aisle": 1, "row_from": 2, "row_to": 3, "at": 5}}
    place, stands = joined(request["tier"])
    x, y = np.array(closure_of(request, stands).area.exterior.coords).T
    assert set(area_at(place, x, y)) == {"B"}
    back = Polygon(np.column_stack(to_local(place, "B", x, y)))
    left, _, right, _ = stands["B"].aisles[0].bounds
    assert back.bounds[0] == pytest.approx(left - 0.01, abs=0.002) and back.bounds[2] == pytest.approx(right + 0.01, abs=0.002)


def test_plan_keeps_people_on_their_sheet(client, venue):  # noqa: F811
    """Phiếu của từng khu đi vào lượt chạy, và phương án không dùng phiếu thì không có thêm trường nào."""
    made = add(client, venue, plan=True, shut=["A-1"])
    assert made.status_code == 202, made.text
    done = finish(client, venue, made.json()["id"])
    assert done["plan"] and done["runs"][0]["remaining"] == 0 and done["exits"]["A-1"] == 0
    with session() as s:
        kept = s.get(Option, done["id"]).request
        plain = s.get(Option, add(client, venue, share=0.05).json()["id"]).request
    plans = {a["code"]: a["plan"] for a in kept["tier"]["areas"]}
    assert set(plans) == {"A", "B"} and "1" not in plans["A"].values()
    assert not {"plan", "first", "head_start"} & set(plain) and not {"plan", "wait"} & {k for a in plain["tier"]["areas"] for k in a}
    fire = {"kind": "fire", "row_from": 2, "row_to": 3, "left": 3, "right": 5, "at": 5}
    assert add(client, venue, plan=True, where="A", incident=fire).status_code == 422


def test_burning_area_leaves_first(client, venue):  # noqa: F811
    fire = {"kind": "fire", "row_from": 2, "row_to": 3, "left": 3, "right": 5, "at": 5}
    assert add(client, venue, where="A", incident=fire, first=["B"], head_start=30).status_code == 422
    assert add(client, venue, where="A", incident=fire, first=["A"]).status_code == 422
    made = add(client, venue, where="A", incident=fire, first=["A"], head_start=30)
    assert made.status_code == 202, made.text
    done = finish(client, venue, made.json()["id"])
    seen = done["runs"][0]
    assert done["first"] == ["A"] and seen["remaining"] == seen["incident"]["hit"] + seen["incident"]["cut_off"]
    assert done["areas"]["B"]["last_out"] > done["areas"]["A"]["last_out"]

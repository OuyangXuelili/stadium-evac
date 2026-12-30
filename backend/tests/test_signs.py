"""Vật rơi và đèn LED ở khán đài có cầu thang giữa hàng ghế. Mặt bằng là giả định, chỉ để thử."""
import json

import numpy as np
import pytest
from shapely import Point

from evac.audience import by_share
from evac.incidents.detour import News
from evac.layout.drawing import stand_from
from evac.layout.from_stand import to_place
from evac.incidents.incident import Incident, fallen_area
from evac.incidents.signs import guide_wells, where_people_go
from scripts.load_stand import load

from .test_api import client, engineer, wait  # noqa: F401
from .test_incident import go
from .test_stairwell import well_spec


@pytest.fixture(scope="module")
def stand():
    return stand_from(well_spec(14))


def ask(stand, inc, spots, doors=("1", "2"), time=100.0):
    place = to_place(stand, list(doors), by_share(stand))
    guide = guide_wells(stand, inc, place, np.random.default_rng(1))
    people = where_people_go(stand, place, spots)
    return guide, people, guide(people, time)


@pytest.mark.parametrize("inc", [Incident(1, 11, 13, 10.0), Incident(1, 6, 8, 10.0, led=False), Incident(2, 1, 2, 10.0, side="")])
def test_nobody_crosses_the_fallen_object(stand, tmp_path, inc):
    result, notes, rows, fps = go(stand, tmp_path, inc)
    area, seen = fallen_area(stand, inc).buffer(-0.05), notes["incident"]
    assert not [1 for f, _, x, y in rows if f / fps > inc.at + 0.5 and area.covers(Point(x, y))]
    assert result.remaining == seen["hit"] + seen["cut_off"] and seen["rerouted"] > 0
    assert bool(seen["leds"]) == inc.led and (seen["lit"] is not None) == inc.led


def test_one_side_lane_blocked_leaves_the_other(stand):
    """Lối phụ trái bị chặn thì người trên lối bậc phía trên vẫn xuống bằng lối phụ phải của chính cầu thang đó."""
    well, inc = stand.wells[0], Incident(1, 6, 8, 0.0, delay=0, follow=1.0, side="trai")
    assert fallen_area(stand, inc).bounds[2] < well.x - well.width / 2
    spot = (well.x - 0.3, 9.5)
    guide, people, moves = ask(stand, inc, [spot])
    assert people[0][2][1] == "trai-1" and moves[0][1][-1] == "thang-1" and "trai-1" not in moves[0][1]


def test_signs_reach_people_who_cannot_see_it_yet(stand):
    """Đứng cách chỗ rơi hơn 5 m: có đèn thì đổi lối ngay, không có đèn thì chưa biết."""
    y, far = max(p[1] for p in stand.seats), (9.0, 8.4)
    lit, dark = (Incident(1, 5, 6, 0.0, led=led, delay=0, follow=1.0) for led in (True, False))
    assert fallen_area(stand, dark).distance(Point(far)) < 5 < fallen_area(stand, dark).distance(Point(9.0, y))
    _, people, moves = ask(stand, lit, [(9.0, y)])
    assert people[0][1] == "1" and moves[0][2] == "2"
    assert not ask(stand, dark, [(9.0, y)])[2]


def test_lamps_never_point_into_the_blocked_part(stand):
    inc = Incident(1, 11, 13, 0.0, delay=0)
    guide, _, _ = ask(stand, inc, stand.seats)
    seen = guide.report()
    shut = [lamp for lamp in seen["leds"] if lamp["shut"]]
    assert shut and all(lamp["to"] == 2 and lamp["dir"][0] > 0.5 for lamp in shut)
    assert all(lamp["to"] == lamp["aisle"] for lamp in seen["leds"] if not lamp["shut"])
    assert len({tuple(lamp["at"]) for lamp in seen["leds"]}) == len(seen["leds"]) == seen["power"]["count"]


def test_people_walking_back_tell_the_others():
    news, crowd = News(), {1: ((5.0, 3.0), "2", ()), 2: ((6.0, 3.0), "1", ())}
    news.turned[1] = (5.0, 3.0)
    news.hear(crowd)
    assert not news.told(crowd[2][0])  # mới quay lại, chưa ai nhìn ra
    news.hear(crowd | {1: ((6.5, 3.0), "2", ())})
    assert news.told(crowd[2][0]) and not news.told((12.0, 3.0))


@pytest.mark.parametrize("wrong, words", [(Incident(1, 12, 13, 1, side="trai"), "ngang cầu thang"), (Incident(1, 6, 6, 1, side="giua"), "trái hoặc phải"), (Incident(3, 1, 1, 1), "Không có lối bậc")])
def test_bad_place_is_explained(stand, wrong, words):
    with pytest.raises(ValueError, match=words):
        fallen_area(stand, wrong)


def test_same_shape_on_the_web(stand):
    """Phía web vẽ trước vùng bị chặn theo cùng cách tính; ở đây giữ số đo để hai bên không lệch nhau."""
    w = stand.wells[0]
    both, right = fallen_area(stand, Incident(1, 6, 7, 1)), fallen_area(stand, Incident(1, 6, 7, 1, side="phai"))
    assert both.bounds == pytest.approx((w.x - w.outer - 0.01, 4.0, w.x + w.outer + 0.01, 5.6))
    assert right.bounds == pytest.approx((w.x + w.inner - 0.01, 4.0, w.x + w.outer + 0.01, 5.6))
    assert json.loads(json.dumps(Incident(1, 6, 7, 1).to_dict()))["side"] == ""


def test_run_and_redirect_from_the_web(client, tmp_path):  # noqa: F811
    """Cả vòng trên web: tạo kịch bản, chạy có đèn, rồi người trực báo vật rơi và xác nhận hướng đèn."""
    (tmp_path / "a.json").write_text(json.dumps(well_spec(10)), encoding="utf-8")
    (tmp_path / "khu.json").write_text(json.dumps({"venue": "Sân thử đèn", "name": "Khu giữa", "drawing": "a.json", "facts": {"limit": 480}, "default": False}), encoding="utf-8")
    area = {"headers": {"x-stand": load(tmp_path / "khu.json")["stand"]}}
    version = client.get("product", **area).json()["version_id"]
    head = client.post("headcounts", data={"name": "Kín ghế", "source": "full"}, **area).json()
    body = {"name": "Vật rơi ở lối phụ", "headcount_id": head["id"], "incident": {"aisle": 1, "row_from": 6, "row_to": 7, "at": 10, "side": "trai"}}
    made = client.post(f"stand-versions/{version}/scenarios", json=body, **area)
    assert made.status_code == 200, made.text
    key = made.json()["id"]
    run = wait(client, client.post(f"scenarios/{key}/runs", json={"mode": "led", "repeats": 1}, **area).json()["id"])["runs"][0]
    seen = run["summary"]["incident"]
    assert run["status"] == "done" and seen["side"] == "trai" and seen["leds"] and run["remaining"] == seen["hit"] + seen["cut_off"]
    order = client.post(f"scenarios/{key}/leds", json={"run_id": run["id"], "at": 15, "aisle": 2, "row_from": 9, "row_to": 10}, **area)
    assert order.status_code == 200, order.text
    assert order.json()["people"] > 0 and order.json()["status"] == "proposed" and all("dir" in lamp for lamp in order.json()["leds"])

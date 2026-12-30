"""Nhận: khán đài giả định đã ghép. Trả: kiểm tra tự chọn lối theo chỗ đông, không vượt lối đang mở, và lối dự phòng phía sau."""
import json

import pytest
from shapely import Polygon

from evac.audience import by_share
from evac.incidents.crossing import close_doors, rows_of
from evac.incidents.detour import Detour
from evac.layout.drawing import stand_from
from evac.layout.from_stand import to_place
from evac.layout.join import Part, join
from evac.layout.place import check
from evac.movement.choosing import Choosing
from evac.movement.engine import Crowd
from evac.movement.walkers import Walkers
from evac.tier import prepare, run_tier

from .test_stairwell import well_spec

FEET = 3, 9, 15


def tunnels(rows=8):
    """Ba lối bậc, mỗi lối một hầm riêng, hàng ghế liền từ lối này sang lối kia."""
    floor = [(0, -9), (18, -9), (18, -5)]
    for x in reversed(FEET):
        floor += [(x + 0.7, -5), (x + 0.7, 0), (x - 0.7, 0), (x - 0.7, -5)]
    seats = [(x0 + 0.5 * i, 0.4 + 0.8 * r) for r in range(rows) for x0, n in ((3.85, 10), (9.85, 10)) for i in range(n)]
    return stand_from({"concourse": floor + [(0, -5)], "obstacles": [], "aisles": [(x - 0.6, x + 0.6, 0.8 * rows) for x in FEET],
                       "seats": seats, "doors": [(x - 1, x + 1) for x in FEET], "bays": []})


@pytest.fixture(scope="module")
def three():
    stand = tunnels()
    return join([Part("A", to_place(stand, ["1", "2", "3"], by_share(stand)))])


def test_crowd_spreads_and_nobody_dithers(three, tmp_path):
    # lối giữa nhận người của hai bên nên đông gấp đôi hai lối kia
    fixed = run_tier(three, tmp_path / "a.sqlite")
    free = run_tier(three, tmp_path / "b.sqlite", choose=True)
    assert free["remaining"] == 0 and free["switched"] > 0 and fixed["switched"] == 0
    assert free["exits"]["A-2"] < fixed["exits"]["A-2"] and free["total_time"] <= fixed["total_time"]
    assert len(json.loads((tmp_path / "b.json").read_text())["chose"]) == free["switched"]


def test_nobody_walks_past_an_open_exit(three):
    closed = prepare(three, None, 1.0, ["A-3"])[1]
    assert {p.dich for p in closed.nguoi if p.cho[0] > 9} == {"A-2"}
    detour = Detour(closed, Polygon(closed.dich["A-3"].vung), rows_of(closed))
    lane = next(p.duong[0] for p in closed.nguoi if p.dich == "A-2")
    cost, rest, goal = detour.after[lane]
    detour.after[lane] = cost + 50, rest, goal  # lối giữa xa hơn hẳn, vẫn không được dẫn đi vượt qua nó
    assert detour.find(14.0, 0.4)[2] == "A-2"


def rear():
    stand = stand_from(well_spec() | {"rear": {"width": 1.4, "length": 5.0, "hall": 4.0}})
    return join([Part("V", to_place(stand, ["1", "2"], by_share(stand)))])


def test_rear_exits_open_only_when_a_stair_is_lost(tmp_path):
    place = rear()
    assert {"V-3", "V-4"} <= set(place.chan) and {p.dich for p in place.nguoi} == {"V-1", "V-2"}
    used = close_doors(place, ["V-1", "V-2"])
    check(used)
    assert {p.dich for p in used.nguoi} == {"V-3", "V-4"}
    done = run_tier(place, tmp_path / "a.sqlite", share=0.2, shut=["V-1", "V-2"], choose=True)
    assert done["remaining"] == 0 and done["exits"]["V-3"] and done["exits"]["V-4"]
    assert set(run_tier(place, tmp_path / "b.sqlite", share=0.05)["exits"]) == {"V-1", "V-2"}


def test_time_at_the_limit_point_is_later(tmp_path):
    done = run_tier(rear(), tmp_path / "a.sqlite", share=0.05, beyond={"V-1": 60, "V-2": 60})
    area = done["areas"]["V"]
    assert area["at_limit"] > area["last_out"] + 60 / 3


def test_lanes_go_straight_in_and_use_the_near_side():
    # từng có hàng ngang miệng cầu thang bị dẫn lên hết lối phụ rồi quay xuống, hai người gặp nhau ở góc và kẹt
    place = rear()
    walkers = Walkers(place, Crowd(place.area, 0.05), 0.15)
    for person in place.nguoi:
        walkers.add(person, 1.0, 0.0, 0.8, 1.0)
    choosing = Choosing(walkers)
    lanes = [lane for row in choosing.rows.values() for *_, found in row for lane in found]
    assert lanes and not any("-len-" in lane[2][0] and lane[3] in ("V-1", "V-2") for lane in lanes)
    top = [lane for lane in lanes if "tren" in lane[2][0]]
    assert top
    for lane in top:
        left, right = (choosing._beside(lane[2], lane[0] + side)[1] for side in (-2, 2))
        assert choosing.detour.tracks[left][1][0] < lane[0] < choosing.detour.tracks[right][1][0]

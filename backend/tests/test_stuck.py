"""Hai lỗi từng làm hỏng lượt chạy: vài người chèn nhau đứng yên mãi, và người bị ép qua mép tường làm JuPedSim dừng.
Kèm chỗ hàng ghế không nối sang khối bên: phải đi dọc hành lang, không leo ngược hầm bên kia."""
from types import SimpleNamespace

import pytest
from shapely import box

from evac.layout.drawing import build_drawing
from evac.layout.from_stand import to_place
from evac.layout.rows import linked
from evac.movement.engine import STEP, Crowd
from evac.movement.squeezing import FIRST, JAM_TIME, STUCK, Squeezing
from tests.test_tunnels import simulate, tunnel_spec


class Jam:
    """Ba người chèn nhau ở miệng hàng ghế, không ai nhúc nhích. Đủ những gì Squeezing đọc ở Walkers."""

    def __init__(self, moving=()):
        self.seated, self.wide, self.capped, self.step, self.body, self.mate = {}, {}, {}, {}, {}, {}
        self.spots, self.moving = {1: (0.0, 0.0), 2: (0.2, 0.1), 3: (0.4, 0.2)}, moving
        self.crowd = SimpleNamespace(time=0.0, places=self.places, place=lambda a: self.places()[a],
                                     near=lambda a, r: list(self.spots), set_body=lambda a, r, push: self.body.update({a: r}))

    def places(self):  # người đang xếp hàng thì vẫn lắc lư vài xăng-ti-mét
        sway = 0.03 * (self.crowd.time % 2)
        return {a: (x + sway * (a in self.moving), y) for a, (x, y) in self.spots.items()}

    def togo(self, a, p):
        return 1.0

    def together(self, a, b):
        return True

    def squeeze(self, a, thin):
        self.body[a] = "lach" if thin else "thuong"


def watch(jam, until):
    s, most = Squeezing(jam, JAM_TIME), 0
    for t in range(int(until)):
        jam.crowd.time = float(t)
        s.update(set())
        most = max(most, sum(r == FIRST for r in jam.body.values()))
    return s, most


def test_locked_people_let_each_other_pass_one_by_one():
    s, most = watch(Jam(), JAM_TIME + STUCK + 40)
    assert s.freed and most == 1


def test_people_waiting_in_line_are_left_alone():
    s, _ = watch(Jam(moving=(1, 2, 3)), JAM_TIME + STUCK + 40)
    assert s.freed == []


@pytest.mark.parametrize("outside,held", [(STEP / 2, True), (STEP * 3, False)])
def test_person_pressed_through_a_wall_is_held(outside, held):
    """Mép tường dời vào, người đứng ngoài một chút thì được giữ rồi đi tiếp; xa hơn một bước là lỗi khác, phải báo."""
    crowd = Crowd(box(0, 0, 10, 3), 0.05)
    a = crowd.add(5, 2.5, crowd.exit_route(box(9, 0, 10, 2)), 0.15, 0.8, speed=1.2)
    room = box(0, 0, 10, 2.5 - outside)
    crowd.ground = room
    assert crowd._hold(switch=True) is held
    if held:
        assert [who for _, who in crowd.slips] == [a]
        crowd.step(400)
        assert not crowd.places() and not crowd.pressed  # đã tự bước vào trong và ra tới cửa


def test_blocks_with_a_gap_use_the_corridor(tmp_path):
    spec = tunnel_spec()
    spec["seats"] = [(x, y) for x, y in spec["seats"] if not 11 < x < 13]  # khoảng trống giữa khối 2 và khối 3
    stand = build_drawing(spec)
    y = spec["seats"][0][1]
    assert linked(stand, 0, 1, y) and not linked(stand, 1, 2, y)
    third = [p for p in to_place(stand, ["1", "2"]).nguoi if p.cho[0] > 12]
    assert third and all(p.duong[0] == "loi-bac-3" for p in third)  # xuống hầm của mình trước, trước đây bị dẫn sang lối bậc 2
    result, detail = simulate(stand, tmp_path, ["1", "2"])
    assert result.remaining == 0 and sum(detail["used"].values()) == len(stand.seats) and detail["used"]["2"] >= len(third)

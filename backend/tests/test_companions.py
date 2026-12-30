"""Hai người đi cùng đợi nhau: đợi có hạn, không làm nghẽn lối bậc."""
from types import SimpleNamespace

from evac.movement.companions import IDLE, WAIT, Companions

LANE = 0.0  # trục lối bậc, đi xuống y = 0


class Fake:
    """Đủ những gì Companions đọc ở Walkers: vị trí, ai còn trong hàng ghế, ai ở ngay sau lưng."""

    def __init__(self, spots, entering, behind=()):
        self.spots, self.entering, self.holding, self.slim = spots, set(entering), {}, {}
        self.path, self.step = {a: ("bac",) for a in spots}, dict.fromkeys(spots, 0)
        self.place = SimpleNamespace(doan={"bac": SimpleNamespace(loai="bac")})
        self.crowd = SimpleNamespace(time=0.0, places=lambda: self.spots, place=lambda a: self.spots[a], near=lambda a, r: behind)

    def along(self, a, p):
        return p[1], abs(p[0] - LANE)

    def togo(self, a, p):
        return p[1] + (abs(p[0] - LANE) if a in self.entering else 0)

    def together(self, a, b):
        return True

    def squeeze(self, a, thin):
        self.slim[a] = thin


def speeds(w, who, until):
    """Tốc độ chờ của một người theo thời gian; người kia cứ nhúc nhích nhưng không ra được."""
    pair, seen = Companions(w, [(1, 2)]), {}
    x, y = w.spots[2]
    for t in range(until):
        w.crowd.time, w.spots[2] = float(t), (x + 0.2 * (t % 2), y)
        pair.update(set())
        seen[t] = w.holding.get(who, 1)
    return seen


def test_waiting_on_the_steps_has_an_end():
    """Từng có người đứng trên bậc hơn 170 giây, cả lối bậc nghẽn theo và ra hết chậm thêm 21%."""
    w = Fake({1: (0.3, 5.0), 2: (2.5, 5.5), 3: (0.3, 5.6)}, entering=[2], behind=[3])
    seen = speeds(w, 1, int(IDLE) + 60)
    assert seen[1] == 0 and all(v == WAIT for t, v in seen.items() if t > IDLE)

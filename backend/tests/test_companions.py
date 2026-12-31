"""Hai người đi cùng đợi nhau: đợi có hạn, không làm nghẽn lối bậc."""
import json
import math
import sqlite3
from contextlib import closing
from types import SimpleNamespace

import pytest

from evac.audience import by_share
from evac.layout.stand import StandSpec, build_stand
from evac.movement.companions import IDLE, WAIT, Companions
from evac.movement.engine import BEHIND, CATCH, Double
from evac.simulate import run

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


def test_the_one_behind_follows_the_same_trail():
    """Trong một khối, người sau đi đúng vết người trước và rút dần về cách BEHIND, không nhảy."""
    pair, last = Double(2, (0.0, 0.0), (1.0, 0.0)), (0.0, 0.0)
    for front in [(1.0 + 0.1 * i, 0.0) for i in range(1, 11)] + [(2.0, 0.1 * i) for i in range(1, 11)]:
        spot = pair.move(front)
        assert math.dist(spot, last) <= 0.1 + CATCH + 1e-9 and (spot[1] == 0 or spot[0] == 2.0)
        last = spot
    assert math.dist(last, front) == pytest.approx(BEHIND)


def test_a_joined_pair_is_still_two_people_and_leaves_together(tmp_path):
    """Hai người ghế cạnh nhau nhập khối thì vẫn đếm là hai người, không ai mất khỏi quỹ đạo và ra cùng lúc."""
    stand = build_stand(StandSpec(rows=4, aisles=1, seats_per_side=4))
    audience = by_share(stand)
    pairs = {tuple(sorted((i, p.mate))) for i, p in enumerate(audience) if p.mate is not None}
    result = run(stand, ["1"], tmp_path / "a.sqlite", audience=audience)
    notes = json.loads((tmp_path / "a.json").read_text())
    with closing(sqlite3.connect(tmp_path / "a.sqlite")) as con:
        last = dict(con.execute("SELECT id, max(frame) FROM trajectory_data GROUP BY id"))
    assert result.remaining == 0 and len(last) == len(audience)
    assert pairs and len(notes["joined"]) == len(pairs) and all(last[a] == last[b] for a, b in notes["joined"])

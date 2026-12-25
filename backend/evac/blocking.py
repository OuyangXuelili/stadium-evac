"""Một vùng sàn mất đi giữa chừng (vật rơi, cháy): bỏ vùng đó khỏi mặt bằng, tách người bị trúng, người bị cô lập, dẫn người còn lại đi vòng.

Ai đi vòng lối nào là việc của incident: một vật có `at`, `area`, `report()` và gọi được, ví dụ Guide (incident.py), Escape (fire.py).
incident nhận {người: (chỗ đứng, đích, các đoạn còn phải đi)}, trả {người: (chỗ đi tới trước, các đoạn, đích)} cho người đổi hướng.

Nhận: Walkers, incident. Trả: ai bị trúng, ai bị cô lập, ai đã đổi hướng."""
import math

from shapely import Point, Polygon

from .engine import overlaps
from .walkers import Walkers

ASK_EVERY = 2.0  # giây giữa hai lần hỏi ai phải đi vòng


class Blocking:
    def __init__(self, walkers: Walkers, incident):
        self.w, self.incident = walkers, incident
        self.next = incident.at if incident else math.inf
        self.hit, self.cut_off, self.switched = set(), set(), set()

    def _start(self) -> None:
        w, area = self.w, self.incident.area
        bodies = {r: area.buffer(r) for r in {w.radius, *w.wide.values()}}
        self.hit = {a for a, p in w.crowd.places().items() if bodies[w.wide.get(a, w.radius)].covers(Point(p))}
        w.crowd.remove(self.hit)
        w.crowd.close_area(area)
        w.forget(self.hit)
        rest, goals = w.place.area.difference(area), w.place.dich
        exits = [e for e in (Polygon(goals[d].vung) for d in goals if d not in w.place.chan) if not overlaps(e, area)]
        ways = [g for g in getattr(rest, "geoms", [rest]) if any(g.intersects(e) for e in exits)]
        self.cut_off = {a for a, p in w.crowd.places().items() if not any(g.distance(Point(p)) < 0.02 for g in ways)}
        for a in self.cut_off:
            w.base[a] = 0.0
            w.pace(a)

    def update(self) -> bool:
        """Trả về True đúng lúc vùng vừa bị chặn."""
        w = self.w
        if w.crowd.time < self.next:
            return False
        begins = self.next == self.incident.at
        if begins:
            self._start()
        self.next += ASK_EVERY
        people = {a: (p, w.target[a], w.path[a][w.step[a]:]) for a, p in w.crowd.places().items() if a not in self.cut_off}
        for a, (spot, route, goal) in self.incident(people, w.crowd.time).items():
            w.turn(a, spot, route, goal)
            self.switched.add(a)
        return begins

"""Một vùng sàn mất đi giữa chừng (vật rơi, cháy): bỏ vùng đó khỏi mặt bằng, tách người bị trúng, người bị cô lập, dẫn người còn lại đi vòng.

Ai đi vòng lối nào là việc của incident: một vật có `at`, `area`, `report()` và gọi được, ví dụ Guide (incident.py), Escape (fire.py).
incident nhận {người: (chỗ đứng, đích, các đoạn còn phải đi)}, trả {người: (chỗ đi tới trước, các đoạn, đích)} cho người đổi hướng.

Có nhiều chỗ bị chặn ở nhiều giờ khác nhau (several.py) thì incident có thêm `stages`: [(giây, mọi chỗ đã bị chặn từ giây đó)].

Nhận: Walkers, incident. Trả: ai bị trúng, ai bị cô lập, ai đã đổi hướng."""
import math

from shapely import LineString, Point, Polygon

from .engine import STEP, overlaps
from .walkers import TWO, Walkers

TOGETHER = 3.5  # mét, giả định, bằng companions.FAR: hai người đi cùng chưa kịp nhập khối mà còn nhìn thấy nhau trong mức này thì đi một hướng
ASK_EVERY = 2.0  # giây giữa hai lần hỏi ai phải đi vòng


class Blocking:
    def __init__(self, walkers: Walkers, incident):
        self.w, self.incident = walkers, incident
        self.next = incident.at if incident else math.inf
        self.waiting = list(getattr(incident, "stages", None) or [(incident.at, incident.area)]) if incident else []
        self.hit, self.cut_off, self.switched = set(), set(), set()
        self.area = None  # mọi chỗ đã bị chặn tới lúc này
        self.hits = []  # mỗi chặng thêm bao nhiêu người bị trúng

    def _hand_in_hand(self, told: dict, people: dict, pairs) -> dict:
        """Hai người đi cùng còn ở gần nhau, giữa hai người không có chỗ bị chặn, thì đổi hướng cùng nhau. Từng để mỗi người tự
        nghe đèn hoặc tự tìm lối gần mình nhất, nên hai người ngồi hai bên lối bậc đi về hai phía, cách nhau tới 29 m."""
        for a, b in pairs:
            if (a in told or b in told) and a in people and b in people:
                (one, *_), (two, *_) = people[a], people[b]
                if math.dist(one, two) <= TOGETHER and self.w.crowd.open.buffer(0.01).covers(LineString([one, two])):
                    way = told.get(a) or told[b]
                    told |= {k: way for k in (a, b) if k in told or self.w.target[k] != way[2]}
        return told

    def _start(self, area) -> None:
        w = self.w
        size = lambda a: w.wide.get(a, w.radius * (TWO if a in w.mate else 1))  # noqa: E731
        bodies = {r: area.buffer(r) for r in {w.radius, w.radius * TWO, *w.wide.values()}}
        hit = {a for a, p in w.crowd.places().items() if bodies[size(a)].covers(Point(p))}
        w.crowd.remove(hit)
        w.crowd.close_area(area)
        w.forget(hit)
        self.hit |= hit
        self.hits.append(len(w.people(hit)))
        rest, goals = w.place.area.difference(area), w.place.dich
        exits = [e for e in (Polygon(goals[d].vung) for d in goals if d not in w.place.chan) if not overlaps(e, area)]
        ways = [g for g in getattr(rest, "geoms", [rest]) if any(g.intersects(e) for e in exits)]
        near = lambda a: 0.02 + STEP * (a in w.crowd.pressed)  # noqa: E731  người đang được giữ ở mép tường vẫn thuộc sàn bên cạnh
        self.cut_off = {a for a, p in w.crowd.places().items() if not any(g.distance(Point(p)) < near(a) for g in ways)}
        for a in self.cut_off:
            w.base[a] = 0.0
            w.pace(a)

    def update(self, pairs=()) -> bool:
        """Trả về True đúng lúc có thêm vùng vừa bị chặn. pairs: các cặp đi cùng chưa nhập thành một khối."""
        w = self.w
        if w.crowd.time < self.next:
            return False
        begins = False
        while self.waiting and w.crowd.time >= self.waiting[0][0]:
            at, area = self.waiting.pop(0)
            self._start(area)
            begins, self.next, self.area = True, at, area
        self.next += ASK_EVERY
        if self.waiting:
            self.next = min(self.next, self.waiting[0][0])
        people = {a: (p, w.target[a], w.path[a][w.step[a]:]) for a, p in w.crowd.places().items() if a not in self.cut_off}
        for a, (spot, route, goal) in self._hand_in_hand(dict(self.incident(people, w.crowd.time)), people, pairs).items():
            w.turn(a, spot, route, goal)
            self.switched.add(a)
        return begins

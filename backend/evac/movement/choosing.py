"""Mỗi người tự chọn lối trong hàng ghế của mình: lối bên trái hay lối bên phải, theo thời gian ước tính. Không ai bị gắn với cửa của khu mình ngồi.

Lúc đầu ai cũng định ra lối gần nhất. Đứng dậy rồi thì nhìn hai lối ở hai đầu hàng: thời gian mỗi lối = thời gian đi bộ, hoặc thời gian
chờ những người đang đứng trước mình ra hết, lấy số lớn hơn. Lợi rõ rệt mới đổi. Đã vào lối bậc thì không quay lại.

Căn cứ: FDS+Evac (VTT W119, 2009), mục 3.4, trang 24 đến 26: chọn lối có thời gian ước tính ngắn nhất gồm đi bộ và xếp hàng, chỉ đổi khi
lối kia tốt hơn rõ rệt, lối bị chặn thì bỏ. Lưu lượng trên bậc: Green Guide 2008, mục 10.6: 66 người/mét/phút.
Giả định: mức lợi để đổi (MIN_GAIN, SHARE); ai cũng nhìn thấy hàng chờ ở hai lối gần mình; chỉ đếm người đã đứng dậy.
Hàng ghế chỉ vừa một người nên trong một đoạn hàng, chỉ người ở ranh giữa hai dòng mới đổi được, để hai dòng không đi ngược nhau.

Nhận: Walkers, vùng đã bị chặn, ai đã được dẫn đi vòng. Trả: ai đổi lối (switched)."""
import math
from bisect import bisect_left, insort

from shapely import LineString, Polygon, get_parts, unary_union

from ..incidents.crossing import for_walkers, rows_of
from ..incidents.detour import INSET, LINK, Detour
from .walkers import Walkers

FLOW = 66 / 60  # người/giây/mét bề rộng bậc
MIN_GAIN = 4.0  # giây, giả định, cùng mức với rerouting.py
SHARE = 0.1  # phần, giả định: phải nhanh hơn ít nhất chừng này so với lối đang đi
EVERY = 2.0  # giây giữa hai lần xét
LEVEL = 0.35  # mét: lệch tâm hàng ít hơn mức này thì coi là còn trong hàng
MOUTH = 0.3  # mét: tới sát lối chừng này thì coi như đã rẽ vào
LOOP = 2.0  # mét: vào thẳng một đoạn sau mà bớt được hơn mức này thì đường đang xét là đường vòng


class Choosing:
    def __init__(self, walkers: Walkers):
        self.w, self.next, self.switched, self.area = walkers, 0.0, set(), None
        place = walkers.place
        self.levels = rows_of(place)
        self.mate = {walkers.ids[i]: walkers.ids[p.di_cung] for i, p in enumerate(place.nguoi) if p.di_cung is not None}
        shut = unary_union([Polygon(g.vung) for d, g in place.dich.items() if d in place.chan])
        self.detour = Detour(for_walkers(place), shut, self.levels)
        self.rows = {y: self._lanes(y) for y in self.levels}

    def _lanes(self, y: float) -> list[list[tuple]]:
        """Các đoạn sàn liền nhau ở tung độ y. Mỗi đoạn: [(hoành độ lối, nửa bề rộng, các đoạn phải qua, đích, còn bao xa, lượt ra mỗi giây, điểm rẽ vào)]."""
        d, best, lanes = self.detour, {}, {}
        for name, (later, way, goal) in d.after.items():
            part, track = d.place.doan[name], d.tracks[name]
            if not part.vung or part.loai != "bac" or abs(track[1][0] - track[2][0]) > 0.3 * abs(track[1][1] - track[2][1]):
                continue
            spot, near = d.join(name, 0.0, y)
            tail = LineString([spot, *track[-2:]])
            if math.dist(spot, near) > INSET + 0.01 or d.area.intersects(tail):  # hàng sát đầu lối vẫn nằm trong lối
                continue
            found = tail.length / d.slow[name] + later, (name, *way), goal, spot
            key = round(spot[0], 1)
            if key not in best or found[0] < best[key][0]:
                best[key] = found
        for far, route, goal, spot in best.values():
            route, spot, far = self._straight(spot, route, far)
            width = next(d.place.doan[n].rong for n in reversed(route) if d.place.doan[n].loai == "bac")
            left, _, right, _ = Polygon(d.place.doan[route[0]].vung).bounds
            lanes[round(spot[0], 1)] = spot[0], (right - left) / 2, route, goal, far, FLOW * width, spot
        x0, _, x1, _ = d.place.area.bounds
        spans = [g.bounds for g in get_parts(d.place.area.intersection(LineString([(x0, y), (x1, y)]))) if g.length > 0.5]
        return [(a, b, sorted(e for e in lanes.values() if a <= e[0] <= b)) for a, _, b, _ in spans]

    def _straight(self, spot, route: tuple, far: float) -> tuple[tuple, tuple, float]:
        """(các đoạn, điểm rẽ vào, còn bao xa). Bỏ khúc đi vòng: hàng ghế ngang miệng cầu thang thì vào thẳng cầu thang,
        không đi hết lối phụ lên trên rồi quay xuống."""
        d = self.detour
        for i in range(len(route) - 1, 0, -1):
            name = route[i]
            if d.place.doan[name].vung and d.floor.covers(LineString([spot, inside := d.tracks[name][1]])):
                short = LineString([spot, *d.tracks[name][1:]]).length / d.slow[name] + d.after[name][0]
                if far - short > LOOP:
                    return route[i:], inside, short
        return route, spot, far

    def _beside(self, route: tuple, x: float) -> tuple:
        """Đầu lối bậc có hai lối phụ như nhau thì đi lối ở phía mình tới, như người ngồi sẵn ở hàng đó."""
        d = self.detour
        if len(route) < 3 or self.area is not None:
            return route
        name, _, *rest = route
        same = [n for n, (_, way, _) in d.after.items() if n != name and list(way) == rest and math.dist(d.ends[name][1], d.ends[n][0]) <= LINK]
        return name, min(same, key=lambda n: abs(d.tracks[n][1][0] - x)), *rest

    def _blocked(self, area) -> None:
        """Có vùng vừa mất đi: lối nào đi qua đó thì không ai đổi sang nữa. Ai đang đi về phía đó là việc của blocking.py."""
        self.area = area
        self.lost = {(y, e[0]) for y, spans in self.rows.items() for *_, lanes in spans for e in lanes if self._cut(e, y, area)}

    def _cut(self, lane: tuple, y: float, area) -> bool:
        tracks = self.detour.tracks
        way = [(lane[0], y), *tracks[lane[2][0]][-2:], *(p for n in lane[2][1:] for p in tracks[n])]
        return area.intersects(LineString(way)) or area.intersects(Polygon(self.detour.place.dich[lane[3]].vung))

    def update(self, area=None, led: set[int] = frozenset()) -> None:
        """area: vùng đã bị chặn giữa chừng. led: ai đã được dẫn đi vòng thì theo đường đó, không chọn lại."""
        w = self.w
        if w.crowd.time < self.next:
            return
        self.next = w.crowd.time + EVERY
        if area is not None and area is not self.area:
            self._blocked(area)
        here = w.crowd.places()
        self.left = {a: w.togo(a, p) for a, p in here.items() if a not in w.seated}
        self.queue = {}
        for a, far in self.left.items():
            self.queue.setdefault(w.target[a], []).extend([far] * len(w.people([a])))
        for line in self.queue.values():
            line.sort()
        members = {}
        for a in w.entering:
            if a in w.wide or a not in here:
                continue
            x, y = here[a]
            level = min(self.levels, key=lambda v: abs(v - y))
            if abs(level - y) > LEVEL:
                continue
            for left, right, lanes in self.rows[level]:
                if left <= x <= right:
                    k = bisect_left(lanes, x, key=lambda e: e[0])
                    if 0 < k < len(lanes) and lanes[k - 1][0] + lanes[k - 1][1] + MOUTH < x < lanes[k][0] - lanes[k][1] - MOUTH:
                        members.setdefault((level, k, left), (lanes[k - 1], lanes[k], []))[2].append((x, a))
        for (level, *_), (one, two, people) in members.items():
            self._share(level, one, two, [a for _, a in sorted(people)], here, led)

    def _share(self, level, one, two, people, here, led) -> None:
        """Xét người ở ranh giữa hai dòng, đổi xong thì xét người kế tiếp."""
        w = self.w
        side = [1 if w.target[a] == two[3] and w.path[a][0] == two[2][0] else 0 if w.target[a] == one[3] and w.path[a][0] == one[2][0] else None for a in people]
        edge = side.count(0)
        if None in side or any(side[:edge]):  # còn người đang đi hướng khác thì để yên cả đoạn
            return
        for step, start, new in ((1, edge, one), (-1, edge - 1, two)):
            old, i, moved = two if new is one else one, start, False
            while 0 <= i < len(people):
                a = people[i]
                pair = [a]
                if (b := self.mate.get(a)) in here:
                    if 0 <= i + step < len(people) and people[i + step] == b:
                        pair.append(b)
                    elif w.target[b] != new[3]:
                        break
                if any(p in w.seated or p in led for p in pair) or not self._better(a, here[a][0], old, new, level):
                    break
                for p in pair:
                    self._turn(p, here[p][0], level, new)
                i, moved = i + step * len(pair), True
            if moved:
                return

    def _better(self, a: int, x: float, old: tuple, new: tuple, level: float) -> bool:
        if self.area is not None and ((level, new[0]) in self.lost or (level, old[0]) in self.lost):
            return False
        now, then = (self._time(a, abs(x - e[0]) + e[4], e, level) for e in (old, new))
        return now - then > max(MIN_GAIN, SHARE * now)

    def _time(self, a: int, metres: float, lane: tuple, level: float) -> float:
        """Giây ước tính để ra hết lối này. metres: quãng đường quy ra đường phẳng."""
        w = self.w
        if w.target[a] == lane[3]:
            mine = self.left[a]
        else:  # đo cùng cách với Walkers.togo
            x1, y1, ux, uy = w.axis[lane[2][0]]
            mine = abs(w.crowd.place(a)[0] - lane[0]) + (lane[0] - x1) * ux + (level - y1) * uy + w.rest(lane[2])
        ahead = bisect_left(self.queue.get(lane[3], []), mine)
        return max(metres / w.base[a], ahead / lane[5])

    def _turn(self, a: int, x: float, level: float, lane: tuple) -> None:
        w = self.w
        line = self.queue[w.target[a]]
        for _ in w.people([a]):
            line.pop(bisect_left(line, self.left[a]))
        w.turn(a, lane[6], self._beside(lane[2], x), lane[3])
        self.left[a] = w.togo(a, (x, level))
        for _ in w.people([a]):
            insort(self.queue.setdefault(lane[3], []), self.left[a])
        self.switched.add(a)

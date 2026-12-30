"""Đèn LED chỉ đường vòng trên mạng điểm và đoạn, dùng được cho khán đài có cầu thang giữa hàng ghế và cho cả tầng.

Mỗi đoạn lối bậc là một nhóm đèn; đoạn bị vật rơi cắt ngang thì phía trước và phía sau chỗ rơi là hai nhóm.
Nhóm nào phía trước còn thông thì đèn giữ nguyên hướng: đã thử cho đèn chuyển bớt cả người còn lối đi sang cầu thang kia,
người cuối ra muộn hơn vì phải len qua hàng ghế. Nhóm bị chặn thì cả nhóm chỉ về một lối ra, chọn bằng phép tính hàng chờ
giống Guide ở incident.py, AI không tự nghĩ ra hướng.
Không có đèn, hoặc không theo đèn, thì tới gần chỗ rơi, hoặc gặp người quay lại, mới biết và đi đường ngắn nhất còn thông.

Nhận: Place, vùng bị chặn, lúc bắt đầu. Trả: ai đổi đường, đi lối nào, và từng đèn đang chỉ đi đâu."""
import math
from collections.abc import Callable
from dataclasses import replace

from shapely import Point, Polygon

from .detour import Detour, News
from ..analysis.hotspots import row_levels
from .incident import DELAY, FOLLOW, LED_ROWS, SEE, WALK, fallen_area, power
from ..layout.place import Place
from .rerouting import FLOW_PER_METRE, MIN_GAIN
from ..layout.stairwell import parts_at

SAMPLE = 8  # tính đường cho chừng này người mỗi nhóm, rải đều, thay cho cả nhóm
TWICE = 0.5  # hai đoạn dùng chung hơn mức này diện tích là một lối đi hai chiều, chỉ gắn đèn một lần


def _number(goal: str):
    return int(goal) if goal.isdigit() else goal


class Signs:
    """Lõi hỏi hàm này mỗi 2 giây sau khi vật rơi."""

    def __init__(self, place: Place, area: Polygon, at: float, levels: list[float], rng, led: bool = True,
                 delay: float = DELAY, follow: float = FOLLOW, see: float = SEE, facts: dict | None = None, skip: set[str] = frozenset(),
                 knows: Callable[[tuple, float], bool] | None = None):
        """facts: phần mô tả sự cố để kèm vào report(). skip: các đích không dẫn đi đâu khác, như lối phẳng của xe lăn.
        knows: đứng ở đây lúc này đã tự biết lối bị chặn chưa; bỏ trống là tới gần see mét, xem several.py."""
        self.knows = knows or (lambda spot, time: self.area.distance(Point(spot)) <= self.see)
        self.place, self.area, self.at, self.levels = place, area, at, levels
        self.led, self.delay, self.follow, self.see, self.facts, self.skip = led, delay, follow, see, facts or {}, skip
        self.any = Detour(place, area, levels)
        self.plain = Detour(place, Polygon(), levels)  # lúc chưa có gì chặn
        self.goals = sorted({goal for _, _, goal in self.any.after.values()})
        self.to = {g: Detour(replace(place, chan=[*place.chan, *(o for o in place.dich if o != g and o not in place.chan)]), area, levels)
                   for g in self.goals} if led else {}
        last = {g.diem: name for name, g in place.dich.items()}
        self.width = {}
        for n, s in place.doan.items():
            if s.den in last and n not in place.chan:  # nhiều đoạn cùng dẫn vào một lối ra thì lấy chỗ hẹp nhất
                self.width[last[s.den]] = min(s.rong, self.width.get(last[s.den], s.rong))
        self.rng, self.obey, self.news, self.signs, self.lit = rng, {}, News(), None, None

    def group(self, spot, parts) -> tuple[str, bool]:
        """Nhóm đèn mà người này đang nhìn thấy: (đoạn, đường phía trước có bị chặn không)."""
        return parts[0], self.any.cut(*spot, parts)

    def choose(self, people: dict[int, tuple]) -> dict[tuple[str, bool], str]:
        """{nhóm đèn bị chặn: lối ra} sao cho lối ra xong sau cùng xong sớm nhất. people: {người: (chỗ đứng, đích, các đoạn còn lại)}."""
        load, members = dict.fromkeys(self.goals, 0), {}
        for spot, goal, parts in people.values():
            key = self.group(spot, parts) if parts else (None, False)
            if key[1]:
                members.setdefault(key, []).append(spot)
            elif goal in load:
                load[goal] += 1
        ways, now = {}, {}
        for key, spots in sorted(members.items()):
            some = sorted(spots)[::max(1, len(spots) // SAMPLE)]
            choices = []
            for goal in self.goals:
                found = [f for f in (self.to[goal].search(*p) for p in some) if f]
                if len(found) * 2 > len(some):  # quá nửa nhóm tới được
                    choices.append((max(f[0] for f in found) / WALK, goal, found[0][1][1][0]))
            first = set()
            for far, goal, part in sorted(choices):
                # hai lối ra cùng bắt đầu bằng một đoạn thì đèn ở đây chỉ như nhau: lấy lối gần, không bắt đi vòng rồi quay lại
                if part not in first:
                    first.add(part)
                    ways.setdefault(key, {})[goal] = far
            if key in ways:
                now[key] = min(ways[key], key=ways[key].get)

        def cost(pick):
            total, far = dict(load), dict.fromkeys(load, 0.0)
            for key, goal in pick.items():
                total[goal] += len(members[key])
                far[goal] = max(far[goal], ways[key][goal])
            return max(n / (FLOW_PER_METRE * self.width[g]) + far[g] for g, n in total.items())

        while tries := [now | {key: goal} for key in now for goal in ways[key] if goal != now[key]]:
            best = min(tries, key=cost)  # đổi từng nhóm một, chừng nào còn lợi rõ
            if cost(best) >= cost(now) - MIN_GAIN:
                break
            now = best
        return now

    def shown(self, key) -> Detour:
        """Đèn của nhóm bị chặn này đang chỉ theo đường nào. Lúc đổi hướng nhóm chưa có ai thì chỉ đường ngắn nhất."""
        return self.to.get((self.signs or {}).get(key), self.any)

    def __call__(self, people: dict[int, tuple], time: float) -> dict[int, tuple]:
        """{người: (điểm đi tới trước, các đoạn, đích)} cho những người đổi đường lúc này."""
        self.news.hear(people)
        people = {a: v for a, v in people.items() if a not in self.news.turned and v[2] and v[1] not in self.skip}
        if self.led and self.signs is None and time >= self.at + self.delay:
            self.signs, self.lit = self.choose(people), time
        out = {}
        for a, (spot, _, parts) in people.items():
            key, way = self.group(spot, parts), None
            if not key[1]:
                continue
            if self.signs is not None:
                if a not in self.obey:
                    self.obey[a] = bool(self.rng.random() < self.follow)
                if self.obey[a]:
                    way = self.shown(key).find(*spot)
            if way is None and (self.knows(spot, time) or self.news.told(spot)):
                way = self.any.find(*spot)
            if way:
                self.news.turned[a] = spot
                out[a] = way
        return out

    # đèn
    def lamps(self) -> list[dict]:
        """Từng đèn: ở đâu, thuộc lối nào, đang chỉ sang lối nào, mũi tên quay hướng nào (dir, chưa có thì theo chiều lối)."""
        out, done = [], []
        pitch = min((b - a for a, b in zip(self.levels, self.levels[1:])), default=0.8) * LED_ROWS
        parts = sorted(((n, s) for n, s in self.place.doan.items() if s.vung and s.loai == "bac" and n in self.any.tracks), key=lambda one: one[1].huong == "len")
        ends = {g.diem for g in self.place.dich.values()}
        for name, s in parts:
            shape = Polygon(s.vung)
            if name not in self.plain.after or any(shape.intersection(o).area > TWICE * min(shape.area, o.area) for o in done):
                continue
            done.append(shape)
            _, rest, goal = self.plain.after[name]
            track = self.any.tracks[name]
            (x0, y0), (x1, y1) = track[1:3]
            if (far := math.dist((x0, y0), (x1, y1))) < 0.01:  # đoạn quá ngắn: một đèn ở giữa, hướng lấy theo hai đầu
                (x0, y0), (x1, y1) = track[0], track[-1]
                far = math.dist((x0, y0), (x1, y1))
            ux, uy = (x1 - x0) / far, (y1 - y0) / far
            count = int(far // pitch) + 1
            spots = [(i, side) for i in range(count) for side in ("trai", "phai")] if s.den not in ends else [(0, "ham")]
            for i, side in spots:
                off = {"trai": -1, "phai": 1, "ham": 0}[side] * s.rong / 2 * (1 if uy >= 0 else -1)
                on = x0 + ux * i * pitch, y0 + uy * i * pitch
                cut = self.any.cut(*on, [name, *rest])
                way = self.shown((name, cut)).find(*on) if cut and self.signs is not None and side != "ham" else None
                turn = way and self._heading(on, way)
                out.append({"id": f"{name}-{side}-{i + 1}", "aisle": _number(goal), "side": side, "at": [round(on[0] + uy * off, 2), round(on[1] - ux * off, 2)],
                            "to": _number(way[2] if way else goal), "shut": cut, "dir": [round(v, 3) for v in (turn or (ux, uy))]})
        return out

    def _heading(self, on, way) -> tuple[float, float] | None:
        """Hướng đi đầu tiên trên đường mới."""
        for x, y in (way[0], *self.any.tracks[way[1][0]][-2:], *(p for n in way[1][1:] for p in self.any.tracks[n])):
            far = math.dist(on, (x, y))
            if far > 0.6:
                return (x - on[0]) / far, (y - on[1]) / far
        return None

    def report(self) -> dict:
        lit = self.lamps() if self.led else []
        return {**self.facts, "area": [list(p) for p in self.area.exterior.coords], "lit": self.lit, "leds": lit,
                "power": power(len(lit)) if self.led else None, "obeyed": sum(self.obey.values()), "asked": len(self.obey)}


def guide_wells(stand, inc, place: Place, rng) -> Signs:
    """Vật rơi trên khán đài có cầu thang giữa hàng ghế."""
    return Signs(place, fallen_area(stand, inc), inc.at, [float(v) for v in row_levels(stand)], rng, inc.led, inc.delay, inc.follow, facts=inc.to_dict())


def where_people_go(stand, place: Place, spots) -> dict[int, tuple]:
    """{số thứ tự: (chỗ đứng, đích, các đoạn còn lại)} đoán từ chỗ đứng, khi chỉ có hình chiếu lại mà không có đường của từng người."""
    opened = [d for d in place.dich if d not in place.chan]
    out = {}
    for i, (x, y) in enumerate(spots):
        door = min(opened, key=lambda d: abs(stand.wells[int(d) - 1].x - x))
        out[i] = (x, y), door, tuple(parts_at(stand.wells, stand.walkable, x, y, door))
    return out

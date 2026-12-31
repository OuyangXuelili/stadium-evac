"""Những người đang đi: ai đang ở đoạn nào trên đường của mình, đi nhanh bao nhiêu, còn bao xa.

Các quy tắc đi đứng (companions.py, squeezing.py, blocking.py, exposure.py) đều đọc và sửa qua lớp Walkers này.

Nhận: Place, đám đông của engine.py, tốc độ và giây khởi hành của từng người. Trả: Walkers."""
import math
from functools import cache

import numpy as np
from shapely import Polygon

from .engine import PUSH, Crowd
from ..layout.place import Place, length

SLIM_RADIUS = 0.12  # mét, giả định: bề ngang khi xoay vai lách qua
TWO = math.sqrt(2)  # khối hai người chiếm diện tích bằng hai người, nên bán kính gấp căn 2, như khối xe lăn ở wheelchair.py
SLIM_PUSH = 2.0  # lực đẩy giữa người với người lúc lách, bình thường là PUSH


def draw(place: Place, rng: np.random.Generator, react: bool) -> tuple[np.ndarray, np.ndarray, list[tuple[int, int]]]:
    """(tốc độ, giây khởi hành, các cặp đi cùng) của từng người, rút theo nhóm. Thứ tự rút không được đổi, không thì seed cũ ra số khác."""
    who, params = place.nguoi, place.thong_so
    low, high = params["toc_do_trong_khoang"]
    mean, spread, *span = params["toc_do_chung"]
    speeds = np.clip(rng.normal(mean, spread, len(who)), *span)
    wait = params["phan_ung"]
    reactions = np.clip(rng.lognormal(np.log(wait["trung_vi"]), wait["do_lech"], len(who)), *wait["khoang"])
    if not react:  # thí nghiệm: mọi người đi ngay khi có hiệu lệnh
        reactions[:] = 0
    pairs = [(i, p.di_cung) for i, p in enumerate(who) if p.di_cung is not None and i < p.di_cung]
    if who[0].nhom is not None:
        groups = params["nhom"]
        means, spreads = np.array([groups[p.nhom]["toc_do"] for p in who]).T
        speeds = np.clip(rng.normal(means, spreads), low, high)
        for i, p in enumerate(who):
            if react and "nhan_tre" in groups[p.nhom]:
                reactions[i] += rng.uniform(*groups[p.nhom]["nhan_tre"])
        for i, j in pairs:  # cùng đi một lúc, theo người chậm hơn
            speeds[i] = speeds[j] = min(speeds[i], speeds[j])
            reactions[i] = reactions[j] = max(reactions[i], reactions[j])
    reactions = reactions + [p.tre for p in who]
    for i, p in enumerate(who):
        speeds[i] = speeds[i] if p.toc_do is None else p.toc_do
        reactions[i] = reactions[i] if p.khoi_hanh is None else p.khoi_hanh
    return speeds, reactions, pairs


class Walkers:
    def __init__(self, place: Place, crowd: Crowd, radius: float):
        self.place, self.crowd, self.radius = place, crowd, radius
        self.ids, self.kind = [], {}  # kind: {người: nhóm}
        self.base, self.target, self.path = {}, {}, {}  # tốc độ riêng, đích, các đoạn phải qua
        self.wide = {}  # thân to, không thu nhỏ được khi lách
        self.mate = {}  # {người trước: người sau} của các cặp đã đi thành một khối
        self.seated = {}  # {người: giây khởi hành} của người chưa đi
        self.step = {}  # đang ở đoạn thứ mấy trên đường của mình
        self.entering = set()  # chưa vào tới đoạn đầu tiên
        self.capped = {}  # {người đang nép trong hàng ghế: tốc độ}, xem passing.py
        self.hazy = {}  # đi bằng mấy phần tốc độ vì khói, xem exposure.py
        self.slow, self.holding = {}, {}  # đi bằng mấy phần tốc độ vì bậc, và để chờ người đi cùng
        # Trục của từng đoạn, để biết ai đi trước ai: còn bao xa dọc trục tới cuối đoạn
        self.axis = {}
        for name, s in place.doan.items():
            (x0, y0), (x1, y1) = place.diem[s.tu].toa_do, place.diem[s.den].toa_do
            far = math.hypot(x0 - x1, y0 - y1)
            self.axis[name] = x1, y1, (x0 - x1) / far, (y0 - y1) / far
        self.entry, self._through, self._after = cache(self._entry), cache(self._exit), cache(self._rest)

    # đường đi
    def _entry(self, x: float, y: float):
        """Đi thẳng tới điểm vào của đoạn đầu tiên trước (với khán đài là giữa lối đi), rồi mới theo đường.
        Nếu nhắm cửa ngay từ ghế thì mọi người chen vào góc hàng ghế và kẹt lại ở đó."""
        return self.crowd.point_route(x, y, 0.1)

    def _exit(self, via, goal):
        return self.crowd.exit_route(Polygon(self.place.dich[goal].vung), via)

    def _rest(self, route, i):
        return sum(length(self.place, s) for s in route[i + 1:])

    def onward(self, route, goal):
        """Đi qua cuối từng đoạn rồi vào đích."""
        ends = (self.place.diem[self.place.doan[s].den] for s in route)
        return self._through(tuple((*e.toa_do, e.ban_kinh) for e in ends if e.ban_kinh), goal)

    # người
    def add(self, person, speed: float, start: float, time_gap: float, wall: float) -> None:
        a = self.crowd.add(*person.cho, self.entry(*person.vao), person.than or self.radius, time_gap, wall)
        if person.than:
            self.wide[a] = person.than
        self.base[a], self.target[a], self.path[a] = float(speed), person.dich, tuple(person.duong)
        self.ids.append(a)
        self.seated[a], self.step[a], self.kind[a] = float(start), 0, person.nhom
        self.entering.add(a)

    def forget(self, people) -> None:
        """Những người này không còn trong mô phỏng."""
        for a in people:
            for book in (self.seated, self.slow, self.holding, self.capped, self.hazy):
                book.pop(a, None)
            self.entering.discard(a)

    def turn(self, a: int, spot, route, goal: str) -> None:
        """Đổi đường: đi tới chỗ spot trước, rồi theo các đoạn mới."""
        self.path[a], self.target[a], self.step[a] = tuple(route), goal, 0
        self.entering.add(a)
        self.crowd.send(a, self.entry(*spot))

    def join(self, front: int, mate: int) -> None:
        """Từ đây hai người đi thành một khối, theo đường của người trước."""
        self.mate[front] = mate
        self.crowd.join(front, mate)
        self.forget([mate])
        self.holding.pop(front, None)
        self.slow.pop(front, None)  # Floor tính lại theo người chậm hơn trên bậc
        self.squeeze(front, False)
        self.pace(front)

    def people(self, ids) -> list[int]:
        """Kể cả người sau của mỗi khối hai người."""
        return list(dict.fromkeys(b for a in ids for b in ((a, self.mate[a]) if a in self.mate else (a,))))

    def pace(self, a: int) -> None:
        self.crowd.set_speed(a, self.capped.get(a, self.base[a]), self.slow.get(a, 1), self.holding.get(a, 1), self.hazy.get(a, 1))

    def squeeze(self, a: int, thin: bool) -> None:
        """Thu người lại để lách, hoặc trở về bình thường."""
        self.crowd.set_body(a, self.wide.get(a) or (min(self.radius, SLIM_RADIUS) if thin else self.radius) * (TWO if a in self.mate else 1), SLIM_PUSH if thin else PUSH)

    # đang ở đâu trên đường
    def along(self, a: int, position) -> tuple[float, float]:
        """(còn bao xa dọc trục, lệch trục bao nhiêu) so với đoạn đang đi."""
        x, y, ux, uy = self.axis[self.path[a][self.step[a]]]
        dx, dy = position[0] - x, position[1] - y
        return dx * ux + dy * uy, abs(dx * uy - dy * ux)

    def togo(self, a: int, position) -> float:
        """Còn bao xa, để biết ai đang đi trước. Qua hết một đoạn thì ghi nhận sang đoạn sau."""
        rest, aside = self.along(a, position)
        while a not in self.entering and self.step[a] < len(self.path[a]) - 1 and rest <= self.place.diem[self.place.doan[self.path[a][self.step[a]]].den].ban_kinh:
            self.step[a] += 1
            rest, aside = self.along(a, position)
        return rest + (aside if a in self.entering else 0) + self._after(self.path[a], self.step[a])

    def rest(self, route) -> float:
        """Chiều dài các đoạn sau đoạn đầu."""
        return self._after(tuple(route), 0)

    def together(self, a: int, b: int) -> bool:
        """Hai người đang cùng một đoạn và người b đã đứng dậy."""
        return b not in self.seated and self.path[b][self.step[b]] == self.path[a][self.step[a]]

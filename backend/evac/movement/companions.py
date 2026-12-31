"""Hai người đi cùng nhau: người đi trước chờ, người đi sau nép vào lách theo.

Nhận: Walkers và các cặp. Trả: ai phải đổi tốc độ, ai đang nép; tốc độ chờ ghi vào Walkers.holding."""
import math

from .walkers import Walkers

GAP = 2.0  # mét: người đi trước chờ khi cách người đi cùng xa hơn mức này. Gần nhất có Huang 2018, dẫn trong arXiv 2107.13293 trang 23:
# phần sau của nhóm đuổi theo khi cách quá khoảng 2 m. Đo lúc đi bộ thường, không phải lúc sơ tán
WAIT = 0.3  # lúc chờ thì đi bằng 30% tốc độ, không dừng hẳn để khỏi chắn lối
MOUTH = 1.2  # mét, giả định: người kia còn trong hàng ghế thì đợi ngay ở miệng hàng, không nép
FAR = 3.5  # mét, giả định: xa hơn mức này thì đứng lại hẳn, miễn là người kia đang tiến tới
IDLE = 30.0  # giây, giả định: người kia đứng yên quá mức này thì lại nhích lên, để không ai chặn đường của ai mãi.
# Cũng là mức đứng đợi lâu nhất trên lối bậc khi có người ngay sau lưng
CLING = 0.8  # mét, giả định: cách xa hơn mức này thì người đi sau nép người lách theo, để không bị chen vào giữa
REACH = 1.1  # mét tính từ giữa lối, giả định: chỉ nép khi đã tới miệng hàng ghế hoặc đang trên lối
CLEAR = 1.0  # mét, giả định: có người ngay sau lưng trong khoảng này thì không đứng đợi, chỉ đi chậm
JOIN = 1.0  # mét, giả định, chừng một tầm tay: cả hai đã đứng dậy, cách nhau trong mức này và không có ai ở giữa thì nắm tay nhau đi thành một khối
ACROSS = 1.2  # mét, giả định, bằng bề rộng lối bậc: hai người ngồi hai bên lối bậc, cùng đã ra tới lối thì bắt tay nhau được kể cả khi có
# người đi giữa, coi như người đó nhường. Không có mức này thì người đi giữa ngăn hai người suốt đường xuống
MOVE = 0.1  # mét, đi ít hơn mức này coi là đứng yên


class Companions:
    def __init__(self, walkers: Walkers, pairs: list[tuple[int, int]]):
        """pairs: mã người của từng cặp."""
        self.w, self.pairs = walkers, pairs
        self.aside = set()  # đang nép vào để đợi
        self.since = {}  # {người: lúc bắt đầu đứng đợi trên lối bậc dù có người ngay sau lưng}
        self.moved = {}  # {người: (chỗ đứng, lần cuối nhích được là lúc nào)}

    def blocks(self, a: int, mate: int) -> bool:
        """Đứng lại ở đây thì chắn người ngay phía sau."""
        w = self.w
        mine = w.togo(a, w.crowd.place(a))
        return any(b not in (a, mate) and w.together(a, b) and w.togo(b, w.crowd.place(b)) > mine for b in w.crowd.near(a, CLEAR))

    def on_steps(self, a: int) -> bool:
        w = self.w
        return w.place.doan[w.path[a][w.step[a]]].loai == "bac"

    def patient(self, a: int) -> bool:
        """Còn đứng đợi trên lối bậc được không. Tính từ lần đầu phải đợi, hết giờ thì thôi hẳn."""
        now = self.w.crowd.time
        return now - self.since.setdefault(a, now) < IDLE

    def coming(self, a: int, here) -> bool:
        """Người đi sau có đang nhích lên không."""
        now = self.w.crowd.time
        spot, since = self.moved.get(a, (None, 0.0))
        if spot is None or math.dist(here[a], spot) > MOVE:
            self.moved[a] = here[a], now
            since = now
        return now - since < IDLE

    def _look(self, a: int, b: int, here, waiting: dict, beside: set) -> None:
        """Xét một cặp: ai phải chờ (waiting) và ai phải nép (beside)."""
        w = self.w
        gap, split = math.dist(here[a], here[b]), (a in w.entering) != (b in w.entering)  # split: một người đã vào lối
        if gap > CLING and not (a in w.entering and b in w.entering):
            last = (a if a in w.entering else b) if split else max(a, b, key=lambda one: w.togo(one, here[one]))
            if w.along(last, here[last])[1] < REACH:
                beside.add(last)
        if gap <= (MOUTH if split else GAP):
            return
        ahead = min(a, b, key=lambda one: w.togo(one, here[one]))
        if split:
            ahead = b if a in w.entering else a
        behind = b if ahead == a else a
        # Có người ngay sau lưng: không đứng lại, nhưng đi chậm và nép để người đi cùng đuổi kịp. Trừ khi người kia còn trong hàng ghế
        # mà mình đã ra lối bậc: đi tiếp thì dòng người chen vào giữa, nên nép vào mép và đứng đợi, nhiều nhất IDLE giây.
        # Đợi không hạn thì vài người đứng ngang nhau làm nghẽn cả lối bậc: khu 1.454 người chặn lối 3 ra hết chậm thêm 21%
        if self.blocks(ahead, behind) and not (split and self.on_steps(ahead) and self.patient(ahead)):
            waiting[ahead] = WAIT
            beside.add(ahead)
            return
        coming = self.coming(behind, here)
        waiting[ahead] = 0.0 if coming and (split or gap > FAR) else WAIT
        if gap > FAR and waiting[ahead] == 0:
            beside.add(ahead)

    def between(self, a: int, b: int, here) -> bool:
        gap = math.dist(here[a], here[b])
        return any(c not in (a, b) and math.dist(here[a], here[c]) + math.dist(here[c], here[b]) < gap + 0.1 for c in self.w.crowd.near(a, gap))

    def join(self, busy) -> None:
        """Cặp nào đã đứng dậy và ở sát nhau thì đi thành một khối tới cửa. busy: ai đang lách, đang nép hoặc không còn đường ra."""
        w, here, apart = self.w, None, []
        for a, b in self.pairs:
            if a in w.seated or b in w.seated or a in busy or b in busy or a in w.wide or b in w.wide or w.target[a] != w.target[b]:
                apart.append((a, b))
                continue
            here = here or w.crowd.places()
            if a not in here or b not in here:
                continue
            gap, out = math.dist(here[a], here[b]), a not in w.entering and b not in w.entering  # out: cả hai đã ra tới lối bậc
            if gap > (ACROSS if out else JOIN) or not out and self.between(a, b, here):
                apart.append((a, b))
                continue
            split = (a in w.entering) != (b in w.entering)
            front = (b if a in w.entering else a) if split else min(a, b, key=lambda one: w.togo(one, here[one]))
            back = b if front == a else a
            self.aside -= {a, b}
            w.join(front, back)
        self.pairs = apart

    def update(self, slim: set[int]) -> set[int]:
        """Xét mọi cặp một lần. slim: những người đang lách chỗ kẹt, không đụng vào. Trả về ai đổi tốc độ chờ."""
        if not self.pairs:
            return set()
        w, here = self.w, self.w.crowd.places()
        waiting, beside = {}, set()
        for a, b in self.pairs:
            if a in here and b in here:
                self._look(a, b, here, waiting, beside)
        turned = {a for a in waiting.keys() | w.holding.keys() if waiting.get(a) != w.holding.get(a)} & here.keys()
        for a in (beside ^ self.aside) & here.keys() - slim:  # đứng đợi thì nép vào cho người khác đi qua
            w.squeeze(a, a in beside)
        self.aside, w.holding = beside, waiting
        return turned

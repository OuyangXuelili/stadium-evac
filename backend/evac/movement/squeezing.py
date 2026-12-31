"""Gỡ chỗ kẹt: ai đứng yên quá lâu ở đầu hàng thì xoay vai lách qua.

Hai người đứng hai bên miệng hàng ghế có thể nhường nhau mãi, khóa cả lối bậc dù phía trước trống. Người thật sẽ
xoay vai lách qua: ai đứng yên quá lâu mà phía trước không còn ai thì thu người lại và đi thẳng tới đích, ít bị người
bên cạnh đẩy lệch, cho tới khi đi được một đoạn. Người đứng giữa đám đông thì không, vì sẽ bị đẩy qua lưng ghế.

Nhận: Walkers, ai đang nép chờ người đi cùng. Trả: ai đang lách (Squeezing.slim). Các số là giả định."""
import math

from .walkers import Walkers

JAM_TIME = 10.0  # giây đứng yên thì được lách
JAM_MOVE = 0.1  # mét, đi ít hơn mức này coi là đứng yên
AHEAD = 1.0  # mét, tầm nhìn để biết phía trước còn ai
SLIM_MOVE = 0.4  # mét, đi được chừng này thì trở lại bình thường
LOOK_EVERY = 1.0  # giây giữa hai lần xét
STUCK = 60.0  # giây: đang lách mà đứng im tuyệt đối suốt chừng này, trong khi phía trước đã trống, thì những người bên cạnh nhường cho qua.
# Giả định: dài hơn hẳn lúc đứng chờ tới lượt trong dòng người, để không đụng tới người đang xếp hàng
FROZEN = 0.01  # mét, xê dịch ít hơn mức này là đứng im tuyệt đối
FIRST = 0.05  # mét, bán kính thân lúc được nhường: người bên cạnh né ra nên coi như không choán chỗ, giống lúc nép ở passing.py


class Squeezing:
    def __init__(self, walkers: Walkers, jam: float):
        self.w, self.jam, self.next = walkers, jam, 0.0
        self.still, self.slim = {}, set()  # still: {người: (chỗ đứng, từ lúc nào)}
        self.frozen = {}  # {người đang lách: (chỗ đứng, đứng im từ lúc nào)}
        self.first = {}  # {người được nhường qua trước: từ lúc nào}
        self.freed = []  # [(giây, người)]: mọi lần phải nhường

    def leads(self, a: int) -> bool:
        """Không còn ai cùng đoạn ở ngay phía trước."""
        w = self.w
        mine = w.togo(a, w.crowd.place(a))
        given_up = {b for b in self.slim if w.crowd.time - self.still[b][1] >= self.jam}  # đã lách mà vẫn vướng: tới lượt người kế bên lách
        return not any(b != a and b not in given_up and w.together(a, b) and w.togo(b, w.crowd.place(b)) < mine for b in w.crowd.near(a, AHEAD))

    def unlock(self, a: int, here, now: float) -> None:
        """Vài người cùng lách, chèn nhau ngang miệng hàng ghế thì đứng cân bằng mãi dù phía trước đã vắng. Nhường nhau từng người một.
        Người xếp hàng chờ thì luôn nhích hoặc lắc lư, chỉ người bị chèn mới đứng im tuyệt đối: lấy đó để phân biệt."""
        w = self.w
        if a in self.first and now - self.first[a] >= self.jam:  # được nhường mà vẫn không qua: tới lượt người khác
            del self.first[a]
            w.squeeze(a, True)
        spot, since = self.frozen.get(a, (None, now))
        if a in w.wide or a in w.capped or spot is None or math.dist(here, spot) > (JAM_MOVE if a in w.mate else FROZEN):  # khối hai người chèn nhau thì rung tại chỗ, không đứng im tuyệt đối
            self.frozen[a] = here, now
        elif now - since >= STUCK and not any(b in self.first or b in self.frozen and self.frozen[b][1] < since for b in w.crowd.near(a, AHEAD)) and self.free(a):
            self.first[a], self.frozen[a] = now, (here, now)
            self.freed.append((now, a))
            w.crowd.set_body(a, FIRST, 0.0)

    def free(self, a: int) -> bool:
        """Như leads(), nhưng không ghi nhận ai sang đoạn sau, để lượt không có ai bị chèn giữ nguyên kết quả."""
        kept = dict(self.w.step)
        try:
            return self.leads(a)
        finally:
            self.w.step.update(kept)

    def update(self, aside: set[int], lost=()) -> None:
        """aside: ai đang nép đợi người đi cùng. lost: ai không còn đường ra vì sự cố, có nhường cũng không đi đâu được."""
        w, now = self.w, self.w.crowd.time
        if now < self.next:
            return
        self.next += LOOK_EVERY
        for a, here in w.crowd.places().items():
            if a in w.seated:
                continue
            spot, since = self.still.get(a, (None, 0))
            if spot is None or math.dist(here, spot) > (SLIM_MOVE if a in self.slim else JAM_MOVE):
                self.still[a] = here, now
                self.frozen.pop(a, None)
                if a in self.slim:
                    self.slim.remove(a)
                    if a not in aside:
                        w.squeeze(a, False)
                    elif a in self.first:
                        w.squeeze(a, True)
                self.first.pop(a, None)
            elif a in self.slim and now - since >= self.jam:
                if a not in lost:
                    self.unlock(a, here, now)
            elif a not in self.slim and now - since >= self.jam and self.leads(a):
                self.slim.add(a)
                self.still[a] = here, now
                w.squeeze(a, True)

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


class Squeezing:
    def __init__(self, walkers: Walkers, jam: float):
        self.w, self.jam, self.next = walkers, jam, 0.0
        self.still, self.slim = {}, set()  # still: {người: (chỗ đứng, từ lúc nào)}

    def leads(self, a: int) -> bool:
        """Không còn ai cùng đoạn ở ngay phía trước."""
        w = self.w
        mine = w.togo(a, w.crowd.place(a))
        given_up = {b for b in self.slim if w.crowd.time - self.still[b][1] >= self.jam}  # đã lách mà vẫn vướng: tới lượt người kế bên lách
        return not any(b != a and b not in given_up and w.together(a, b) and w.togo(b, w.crowd.place(b)) < mine for b in w.crowd.near(a, AHEAD))

    def update(self, aside: set[int]) -> None:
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
                if a in self.slim:
                    self.slim.remove(a)
                    if a not in aside:
                        w.squeeze(a, False)
            elif a not in self.slim and now - since >= self.jam and self.leads(a):
                self.slim.add(a)
                self.still[a] = here, now
                w.squeeze(a, True)

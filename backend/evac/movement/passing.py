"""Hai người đi ngược chiều gặp nhau trong hàng ghế: một người nép vào ghế cho người kia đi qua.

Hàng ghế chỉ vừa một người. Bình thường hai người cùng hàng không đi ngược nhau, nhưng khi một khu bị chặn hết lối thì có
người từ khối khác đi xuyên qua hàng để sang khu bên cạnh, gặp người trong hàng đang đi ra. Đứng nhìn nhau quá lâu thì bên
ít người đi cùng chiều hơn nhường, tới khi phía trước không còn ai đi ngược lại. Người được nhường xoay vai mà qua.

Nhận: Walkers, ai đang lách (squeezing.py). Trả: ai đang nép (Passing.tucked). Các số là giả định."""
import math

from shapely import Point

from .walkers import Walkers

AFTER = 10.0  # giây hai người vướng nhau liên tục, cùng mức với JAM_TIME ở squeezing.py
SLOW = 0.3  # m/s, chậm hơn mức này coi là đang vướng
MEET = 0.7  # mét, gần chừng này là đang vướng nhau
PASS = 1.5  # mét, người đi ngược chiều tới gần chừng này thì xoay vai để qua
GROUP = 3.0  # mét, đếm người đi cùng chiều trong tầm này để biết bên nào đông hơn
LONGEST = 60.0  # giây, nhường quá mức này thì đi tiếp, không nép mãi
TUCKED = 0.03  # mét, bán kính thân lúc nép: đã vào chỗ ghế nên gần như không choán lối
SHIFT = 0.3  # m/s, nép chậm thôi: bước dài hơn khoảng hở tới lưng ghế thì JuPedSim đưa người ra ngoài sàn
SIDES = 0.3, 0.25, 0.2, 0.15, 0.1  # mét, nép sang bên bao xa: chọn mức xa nhất còn nằm trong sàn
EVERY = 1.0  # giây giữa hai lần xét


class Passing:
    def __init__(self, walkers: Walkers):
        self.w, self.next = walkers, 0.0
        self.tucked = {}  # {người đang nép: (từ lúc nào, hướng định đi, đường cũ)}
        self.thin = set()  # đang xoay vai đi qua người nép
        self.met = {}  # {hai người đang vướng nhau: từ lúc nào}
        self.last = {}  # chỗ đứng ở lần xét trước

    def way(self, a: int) -> tuple[float, float, float]:
        return self.tucked[a][1] if a in self.tucked else self.w.crowd.heading(a)

    def against(self, a: int, distance: float) -> list[int]:
        """Những người gần đó đang đi ngược chiều với người này, và ai cũng phải đi quá chỗ người kia. Hai người từ hai bên
        cùng ra một lối bậc cũng quay mặt vào nhau, nhưng chỗ cần tới nằm giữa hai người nên không tính."""
        w, (ux, uy, far) = self.w, self.way(a)
        x, y = w.crowd.place(a)
        out = []
        for b in w.crowd.near(a, distance):
            if b == a or b in w.seated or b in self.tucked:
                continue
            (bx, by), (vx, vy, rest) = w.crowd.place(b), w.crowd.heading(b)
            gap = math.dist((x, y), (bx, by))
            if ux * vx + uy * vy < -0.7 and (bx - x) * ux + (by - y) * uy > -0.1 and gap < min(far, rest):
                out.append(b)
        return out

    def group(self, a: int) -> int:
        """Số người gần đó đi cùng chiều."""
        w, (ux, uy, _) = self.w, self.way(a)
        return sum(b != a and b not in w.seated and ux * vx + uy * vy > 0.7 for b in w.crowd.near(a, GROUP) for vx, vy, _ in [self.way(b)])

    def tuck(self, a: int, other: int) -> None:
        """Nép sang bên trống hơn so với người kia."""
        w = self.w
        (x, y), (bx, by), (ux, uy, _) = w.crowd.place(a), w.crowd.place(other), self.way(a)
        side = -1 if (bx - x) * -uy + (by - y) * ux > 0 else 1
        spots = [(x - s * d * uy, y + s * d * ux) for d in SIDES for s in (side, -side)]
        spot = next((p for p in spots if w.crowd.open.contains(Point(p).buffer(2 * TUCKED))), (x, y))
        self.tucked[a] = w.crowd.time, self.way(a), w.crowd.step_aside(a, *spot)
        w.crowd.set_body(a, TUCKED, 0.0)
        w.capped[a] = SHIFT
        w.pace(a)

    def update(self, slim: set[int]) -> None:
        """slim: ai đang lách chỗ kẹt."""
        w, now = self.w, self.w.crowd.time
        if now < self.next:
            return
        self.next = now + EVERY
        here, met = w.crowd.places(), {}
        for a in [a for a in self.tucked if a not in here or now - self.tucked[a][0] > LONGEST or not self.against(a, MEET)]:
            kept = self.tucked.pop(a)[2]
            w.capped.pop(a, None)
            if a in here:
                w.crowd.resume(a, kept)
                w.squeeze(a, a in slim)
                w.pace(a)
        slow = {a for a, p in here.items() if a not in w.seated and a not in self.tucked and a not in w.wide
                and math.dist(p, self.last.get(a, p)) < SLOW * EVERY}
        self.last = here
        for a in sorted(slow):
            for b in self.against(a, MEET):
                if a < b and b in slow:
                    met[a, b] = self.met.get((a, b), now)
        for (a, b), since in met.items():
            if now - since >= AFTER and a not in self.tucked and b not in self.tucked:
                yields = min(a, b, key=lambda one: (self.group(one), -one))
                self.tuck(yields, b if yields == a else a)
        self.met = met
        thin = {b for a in self.tucked for b in self.against(a, PASS) if b not in w.wide}
        for b in (thin ^ self.thin) & here.keys() - slim - self.tucked.keys():
            w.squeeze(b, b in thin)
        self.thin = thin

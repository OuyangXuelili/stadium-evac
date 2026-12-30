"""Vật rơi từ trên cao chặn một khoảng lối bậc, và đèn LED chỉ đường đi vòng.

Khi cháy, mái và thiết bị treo có thể rơi xuống. Khoảng bị vật rơi che thì không ai đi qua được nữa. Ở đây chỉ mô phỏng việc mất lối đi, không mô phỏng lửa, khói hay nhiệt.

LED gắn hai bên lối bậc. Mỗi bên lối bậc, mỗi phía của chỗ rơi là một nhóm đèn chỉ về một lối bậc.
Hướng được chọn bằng phép tính hàng chờ dưới đây; AI không tự nghĩ ra hướng đi.
Guide dùng cho khán đài có hầm riêng ở từng lối bậc. Khán đài có cầu thang giữa hàng ghế dùng Signs ở signs.py.

Nhận: chỗ vật rơi, lúc rơi, hướng đèn. Trả: đoạn lối bậc bị chặn, đường đi vòng."""
import itertools
import math
from dataclasses import asdict, dataclass

from shapely import Point, Polygon, box, unary_union

from .detour import News
from ..analysis.hotspots import row_levels
from .rerouting import FLOW_PER_METRE
from ..layout.rows import linked
from ..layout.stand import Stand

FOLLOW = 0.66  # Galea và cộng sự 2017, thử ở nhà ga, đèn mũi tên động kèm loa: 66% đi theo hướng được chỉ
DELAY = 15.0  # giây từ lúc rơi tới lúc đèn đổi hướng (camera thấy, người trực xác nhận), giả định
SEE = 5.0  # mét, giả định: không có đèn thì tới gần chừng này mới biết lối đã bị chặn
WALK = 1.0  # m/s, chỉ để so quãng đường giữa các hướng
LED_ROWS = 4  # cứ chừng này hàng ghế có một cặp đèn, giả định
LED_WATT = 5.0  # W mỗi đèn, giả định, phải thay bằng số của đèn được chọn
LED_HOURS = 3.0  # giờ chạy khi mất điện: SGSA, mục Auxiliary power


@dataclass(frozen=True)
class Incident:
    aisle: int  # số thứ tự lối bậc, từ 1
    row_from: int  # hàng 1 gần lối ra nhất
    row_to: int
    at: float  # giây sau hiệu lệnh
    led: bool = True
    delay: float = DELAY
    follow: float = FOLLOW
    side: str = ""  # "trai" hoặc "phai": chỉ một trong hai lối phụ cạnh cầu thang; bỏ trống là cả bề ngang lối

    def to_dict(self) -> dict:
        return asdict(self)


def fallen_area(stand: Stand, inc: Incident) -> Polygon:
    """Khoảng lối bậc không đi qua được nữa."""
    levels = row_levels(stand)
    if not 1 <= inc.aisle <= len(stand.aisles):
        raise ValueError(f"Không có lối bậc {inc.aisle}")
    if not 1 <= inc.row_from <= inc.row_to <= len(levels):
        raise ValueError(f"Hàng ghế phải từ 1 đến {len(levels)}")
    if inc.side not in ("", "trai", "phai"):
        raise ValueError("Bên bị vật rơi chặn chỉ là trái hoặc phải")
    if not stand.tunnels:
        raise ValueError("Kịch bản vật rơi hiện chỉ dùng cho khán đài có hầm riêng ở từng lối bậc")
    left, _, right, _ = stand.aisles[inc.aisle - 1].bounds
    half = (levels[1] - levels[0]) / 2 if len(levels) > 1 else 0.4
    low, high = levels[inc.row_from - 1] - half, levels[inc.row_to - 1] + half
    if stand.wells:
        return _on_well(stand.wells[inc.aisle - 1], low, high, inc.side)
    if inc.side:
        raise ValueError("Chỉ khán đài có cầu thang giữa hàng ghế mới có hai lối phụ để chọn bên")
    return box(left - 0.01, low, right + 0.01, high)


def _on_well(w, low: float, high: float, side: str) -> Polygon:
    """Vật rơi quanh một cầu thang, từ độ cao low tới high. Ngang cầu thang thì lối gồm lòng thang và hai lối phụ."""
    beside = max(low, w.mouth), min(high, w.landing)
    if side:
        if beside[0] >= beside[1]:
            raise ValueError("Chỉ hàng ghế ngang cầu thang mới có hai lối phụ để chọn bên")
        a, b = sorted((w.x + s * v for s in [-1 if side == "trai" else 1] for v in (w.inner, w.outer)))
        return box(a - 0.01, beside[0], b + 0.01, beside[1])
    parts = [(w.aisle / 2, low, min(high, w.mouth)), (w.outer, *beside), (w.aisle / 2, max(low, w.landing), high)]
    return unary_union([box(w.x - half - 0.01, a, w.x + half + 0.01, b) for half, a, b in parts if a < b])


def leds(stand: Stand) -> list[dict]:
    """Vị trí đèn: hai bên mỗi lối bậc, cách nhau LED_ROWS hàng, và một đèn ở miệng mỗi hầm."""
    levels, out = row_levels(stand), []
    for i, area in enumerate(stand.aisles, 1):
        left, _, right, _ = area.bounds
        out.append({"id": f"L{i}-ham", "aisle": i, "side": "ham", "at": [round((left + right) / 2, 2), 0.0]})
        for r in range(0, len(levels), LED_ROWS):
            for side, x in (("trai", left), ("phai", right)):
                out.append({"id": f"L{i}-{side}-{r + 1}", "aisle": i, "side": side, "row": r + 1, "at": [round(x, 2), round(float(levels[r]), 2)]})
    return out


def power(count: int) -> dict:
    return {"count": count, "watt": LED_WATT, "hours": LED_HOURS, "total_watt": count * LED_WATT, "battery_wh": count * LED_WATT * LED_HOURS}


class Guide:
    """Ai phải đi vòng, vòng sang lối nào. Lõi hỏi hàm này mỗi 2 giây sau khi vật rơi."""

    def __init__(self, stand: Stand, inc: Incident, rng, open_exits: list[str] | None = None):
        """open_exits: các lối đang mở, bỏ trống là mở hết. Không bao giờ chỉ người sang lối đang đóng."""
        self.open = {int(d) for d in (stand.exits if open_exits is None else open_exits)}
        self.stand, self.inc, self.at = stand, inc, inc.at
        self.area = fallen_area(stand, inc)
        self.levels = [float(v) for v in row_levels(stand)]
        self.low, self.high = self.area.bounds[1], self.area.bounds[3]
        self.rng, self.obey, self.signs, self.moved, self.lit = rng, {}, None, set(), None
        self.news = News()

    # chỗ đứng
    def above(self, y: float) -> bool:
        return y > self.low

    def cell(self, x: float) -> tuple[int, str]:
        i = min(range(len(self.stand.lanes)), key=lambda k: abs(self.stand.lanes[k] - x))
        return i + 1, "trai" if x < self.stand.lanes[i] else "phai"

    def on_stairs(self, x: float) -> bool:
        return any(a.bounds[0] <= x <= a.bounds[2] for a in self.stand.aisles)

    def usable(self, y: float) -> list[int]:
        return [i for i in range(1, len(self.stand.lanes) + 1) if i in self.open and (i != self.inc.aisle or not self.above(y))]

    def beside(self, x: float, y: float) -> list[int]:
        """Lối bậc còn dùng được kề bên trái và kề bên phải, đi ngang hàng ghế tới được."""
        lanes, own, row = self.stand.lanes, self.cell(x)[0], self.row(x, y)
        ok = [i for i in self.usable(y) if linked(self.stand, own - 1, i - 1, row)]
        if self.low < row < self.high:  # hàng ghế bị vật rơi chắn ngay đầu hàng: chỉ ra được phía bên này
            shut = lanes[self.inc.aisle - 1]
            ok = [i for i in ok if (lanes[i - 1] > shut) == (x > shut)]
        return [i for i in ok if lanes[i - 1] <= x][-1:] + [i for i in ok if lanes[i - 1] > x][:1]

    def row(self, x: float, y: float) -> float:
        """Hàng ghế để đi ngang; đang ở trên lối bậc bị chặn thì lấy hàng phía trên chỗ rơi."""
        shut = self.stand.aisles[self.inc.aisle - 1].bounds
        ok = [v for v in self.levels if v > self.high] if shut[0] <= x <= shut[2] and self.above(y) else self.levels
        return min(ok or self.levels, key=lambda v: abs(v - y))

    def choose(self, people: dict[int, tuple[tuple[float, float], int]]) -> dict[tuple, int]:
        """Mỗi nhóm đèn (lối bậc, bên, trên hay dưới chỗ rơi) chỉ về lối nào thì hàng chờ dài nhất ngắn nhất."""
        lanes, load, cells = self.stand.lanes, dict.fromkeys(range(1, len(self.stand.lanes) + 1), 0), {}
        for (x, y), goal in people.values():
            if y <= 0:
                continue
            if self.on_stairs(x) and goal != self.inc.aisle or self.on_stairs(x) and not self.above(y):
                load[goal] += 1  # đã ở trên lối bậc của mình thì đi tiếp
            else:
                cells.setdefault((*self.cell(x), self.above(y)), []).append((x, y))
        choices = {k: sorted({i for p in cells[k] for i in self.beside(*p)}) for k in sorted(cells)}
        keys = [k for k in choices if choices[k]]  # nhóm không còn lối nào tới được thì không có đèn nào chỉ giúp được
        options = [choices[k] for k in keys]
        width = {i: a.bounds[2] - a.bounds[0] for i, a in enumerate(self.stand.aisles, 1)}
        best = None
        for pick in itertools.product(*options):
            # không để hai dòng người đi ngược chiều trong cùng hàng ghế
            if any(ka[2] == kb[2] and a > b for (ka, a), (kb, b) in itertools.combinations(zip(keys, pick), 2)):
                continue
            total = dict(load)
            far = dict.fromkeys(total, 0.0)
            walk = 0.0
            for k, i in zip(keys, pick):
                total[i] += len(cells[k])
                for x, _ in cells[k]:
                    d = abs(x - lanes[i - 1])
                    walk += d
                    far[i] = max(far[i], d)
            cost = max(n / (FLOW_PER_METRE * width[i]) + far[i] / WALK for i, n in total.items()), walk
            if best is None or cost < best[0]:
                best = cost, dict(zip(keys, pick))
        return best[1] if best else {}

    def __call__(self, people: dict[int, tuple], time: float) -> dict[int, tuple]:
        """{người: (điểm vào lối bậc, các đoạn, đích)} cho những người đổi hướng lúc này."""
        now = {a: (p, int(g)) for a, (p, g, *_) in people.items() if g in self.stand.exits}  # xe lăn đi lối phẳng riêng
        out = {}
        self.news.hear(now)
        if self.inc.led and self.signs is None and time >= self.at + self.inc.delay:
            self.signs, self.lit = self.choose(now), time
        for a, ((x, y), goal) in now.items():
            if y <= 0 or a in self.moved:
                continue
            cut = goal == self.inc.aisle and self.above(y)  # đang đi tới lối đã bị chặn
            stairs = self.on_stairs(x)
            to = None
            if self.signs is not None and (cut or not stairs):
                if a not in self.obey:
                    self.obey[a] = self.rng.random() < self.inc.follow
                if self.obey[a]:
                    to = self.signs.get((*self.cell(x), self.above(y)))
                    if to not in self.beside(x, y):
                        to = None
            if to is None and cut and (self.area.distance(Point(x, y)) <= SEE or self.news.told((x, y))):
                near = self.beside(x, y)
                to = min(near, key=lambda i: abs(self.stand.lanes[i - 1] - x)) if near else None
            if to is None:
                continue
            self.moved.add(a)
            if to != goal:
                self.news.turned[a] = x, y
                out[a] = (self.stand.lanes[to - 1], self.row(x, y)), (f"loi-bac-{to}",), str(to)
        return out

    def report(self) -> dict:
        lit = leds(self.stand)
        for one in lit:
            one["to"] = one["aisle"] if one["side"] == "ham" else (self.signs or {}).get(
                (one["aisle"], one["side"], self.above(one["at"][1])), one["aisle"])
            one["shut"] = one["aisle"] == self.inc.aisle and one["side"] != "ham" and self.above(one["at"][1])
        return {**self.inc.to_dict(), "area": [list(p) for p in self.area.exterior.coords],
                "lit": self.lit, "leds": lit if self.inc.led else [], "power": power(len(lit)) if self.inc.led else None,
                "obeyed": sum(self.obey.values()), "asked": len(self.obey)}

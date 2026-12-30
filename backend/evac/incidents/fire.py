"""Vùng cháy trên khán đài: từ giây đã chọn không ai đi qua được, người chưa ra phải tìm lối khác.

Vùng cháy đứng yên, không mô phỏng lửa lan. Khói, khí độc và nhiệt chỉ tính khi người dùng nhập số của đám cháy, xem exposure.py.
Người còn trong vùng lúc bắt đầu chặn được đếm riêng, không kết luận họ ra sao.
Muốn thay bằng mô hình cháy khác thì viết một lớp có cùng at, area, cách gọi và report() như Escape; lõi (core.py) giữ nguyên.

Nhận: vùng cháy trên mặt bằng, lúc bắt đầu chặn. Trả: ai phải đổi sang lối nào, và vùng bị chặn để vẽ."""
from dataclasses import asdict, dataclass

from shapely import Polygon, box, unary_union

from .detour import Detour, News, turn_back
from .exposure import Air, nearby
from ..analysis.hotspots import row_levels
from ..layout.place import Place
from ..layout.rows import linked
from ..layout.stairwell import passages
from ..layout.stand import Stand

# Mét, giả định có căn cứ: tới gần chừng này thì biết lối đã bị cháy chặn. Engineers Australia, Tenability Criteria 2014, trang 15:
# tầm nhìn 10 m cho không gian lớn, 5 m cho phòng nhỏ cỡ 10 m. Đó là tiêu chí thiết kế khi có khói, không phải số đo hành vi.
SEE = 10.0


@dataclass(frozen=True)
class Fire:
    left: float  # mét, theo trục ngang của mặt bằng
    right: float
    row_from: int  # hàng 1 gần lối ra nhất
    row_to: int
    at: float  # giây sau hiệu lệnh
    see: float = SEE  # mét
    air: Air | None = None  # số liệu khói và nhiệt người dùng nhập, bỏ trống thì chỉ tính mất lối đi


def aisles_hit(stand: Stand, fire: Fire) -> list[int]:
    """Các lối bậc bị vùng cháy chạm vào, đánh số từ 1. Chạm một phần cũng coi là mất cả bề rộng lối."""
    return [i for i, a in enumerate(stand.aisles, 1) if a.bounds[0] < fire.right and a.bounds[2] > fire.left]


def fire_area(stand: Stand, fire: Fire) -> Polygon:
    """Vùng không đi qua được nữa."""
    if not stand.tunnels:
        raise ValueError("Vùng cháy hiện chỉ dùng cho khán đài có hầm riêng hoặc cầu thang riêng ở từng lối bậc")
    levels = row_levels(stand)
    if not 1 <= fire.row_from <= fire.row_to <= len(levels):
        raise ValueError(f"Hàng ghế phải từ 1 đến {len(levels)}")
    low, _, high, _ = stand.walkable.bounds
    if not low <= fire.left < fire.right <= high:
        raise ValueError(f"Vùng cháy phải nằm trong khán đài, từ {low:.1f} đến {high:.1f} m")
    half = (levels[1] - levels[0]) / 2 if len(levels) > 1 else 0.4
    bottom, top = levels[fire.row_from - 1] - half, levels[fire.row_to - 1] + half
    if stand.wells:
        # Không lấy hình chữ nhật bao ngoài: chỗ rẽ nằm trên đầu cầu thang, cháy ở đó không chặn lòng cầu thang bên dưới
        chosen, band = box(fire.left, bottom, fire.right, top), box(low, bottom, high, top)
        lost = [p.buffer(0.01, join_style="mitre").intersection(band) for p in passages(stand.wells, stand.aisles[0].bounds[3]) if p.intersection(chosen).area > 1e-6]
        return unary_union([chosen, *lost])
    hit = [stand.aisles[i - 1].bounds for i in aisles_hit(stand, fire)]
    return box(min([fire.left, *(b[0] - 0.01 for b in hit)]), bottom, max([fire.right, *(b[2] + 0.01 for b in hit)]), top)


class Escape:
    """Lõi hỏi hàm này mỗi 2 giây sau khi cháy: ai đổi sang lối nào."""

    def __init__(self, stand: Stand, fire: Fire, place: Place | None = None):
        """place: mặt bằng đã đổi sang định dạng chung, để biết lối nào đang đóng. Bắt buộc với khán đài có cầu thang giữa hàng ghế."""
        self.stand, self.fire, self.at, self.air, self.area = stand, fire, fire.at, fire.air, fire_area(stand, fire)
        self.left, self.low, self.right, self.high = self.area.bounds
        self.levels, self.hit = [float(v) for v in row_levels(stand)], set(aisles_hit(stand, fire))
        self.shut = set(place.chan) if place else set()
        self.detour, self.news = Detour(place, self.area, self.levels) if stand.wells else None, News()

    def ways(self, x: float, y: float) -> tuple[float, list[int]]:
        """Hàng ghế để đi ngang, và các lối bậc tới được từ đó mà không phải qua vùng cháy."""
        on = next((i for i, a in enumerate(self.stand.aisles, 1) if a.bounds[0] <= x <= a.bounds[2]), None)
        # đang ở trên lối bậc đã mất, phía trên vùng cháy: phải lên hàng ghế phía trên rồi mới đi ngang
        rows = [v for v in self.levels if v > self.high] if on in self.hit and y > self.low else self.levels
        row = min(rows or self.levels, key=lambda v: abs(v - y))
        own = min(range(len(self.stand.lanes)), key=lambda i: abs(self.stand.lanes[i] - x))

        def free(i):
            lane = self.stand.lanes[i - 1]
            if str(i) in self.shut or i in self.hit and row > self.low or not linked(self.stand, own, i - 1, row):
                return False
            return not (self.low < row < self.high and min(x, lane) < self.right and max(x, lane) > self.left)
        return row, [i for i in range(1, len(self.stand.lanes) + 1) if free(i)]

    def __call__(self, people: dict[int, tuple], time: float) -> dict[int, tuple]:
        """people: {người: (chỗ đứng, đích, các đoạn còn phải đi)}.
        Trả {người: (điểm vào lối bậc, các đoạn, đích)} cho những người đổi hướng lúc này."""
        if self.detour:
            return turn_back(self.detour, self.news, people, lambda p: nearby(self.area, p, self.fire.see, self.air, time))
        out, lanes = {}, self.stand.lanes
        self.news.hear(people)
        for a, ((x, y), goal, *_) in people.items():
            if goal not in self.stand.exits:  # xe lăn đi lối phẳng riêng
                continue
            if y <= 0 or not (nearby(self.area, (x, y), self.fire.see, self.air, time) or self.news.told((x, y))):
                continue
            row, ways = self.ways(x, y)
            if int(goal) in ways or not ways:
                continue
            to = min(ways, key=lambda i: abs(lanes[i - 1] - x))
            self.news.turned[a] = x, y
            out[a] = (lanes[to - 1], row), (f"loi-bac-{to}",), str(to)
        return out

    def report(self) -> dict:
        return {"kind": "fire", **{k: v for k, v in asdict(self.fire).items() if k != "air"}, "aisles": sorted(self.hit), "area": [list(p) for p in self.area.exterior.coords],
                "lit": None, "leds": [], "power": None, "obeyed": 0, "asked": 0}

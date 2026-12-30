"""Tạo mặt bằng 2D của một khán đài từ thông số (đơn vị: mét).

Nhận: số hàng, số lối, bề rộng. Trả: Stand: vùng đi được, ghế, lối bậc, cửa."""
from dataclasses import dataclass, field
from functools import cached_property

from shapely import Polygon, box, unary_union


@dataclass(frozen=True)
class StandSpec:
    rows: int = 10
    aisles: int = 4
    seats_per_side: int = 6  # số ghế mỗi bên của một lối đi, trong một hàng
    seat_width: float = 0.5
    row_depth: float = 0.8
    row_clear: float = 0.55  # phần đi lại được của hàng ghế
    aisle_width: float = 1.2
    concourse_depth: float = 5.0  # hành lang phía dưới khán đài
    doors: int = 4  # chia đều trên tường ngoài của hành lang
    door_width: float = 1.2


@dataclass(frozen=True)
class Stand:
    walkable: Polygon
    aisles: list[Polygon]  # cầu thang: đi chậm
    seats: list[tuple[float, float]]
    exits: dict[str, Polygon]
    width: float
    depth: float  # độ sâu hành lang
    # mỗi lối bậc i có đường hầm riêng ra cửa i + 1; muốn đổi cửa phải đi ngang hàng ghế
    tunnels: bool = False
    # cầu thang đi xuống nằm giữa hàng ghế, xem stairwell.py; khi có thì tunnels cũng đúng và depth = 0
    wells: tuple = ()
    bays: tuple = ()  # khoang xe lăn, xem wheelchair.py
    rear: dict = field(default_factory=dict)  # {tên: vạch} các lối dự phòng phía sau, xem stairwell.py

    @cached_property
    def lanes(self) -> list[float]:
        """Trục giữa của từng lối bậc."""
        return [a.centroid.x for a in self.aisles]

    @cached_property
    def linked(self) -> dict:
        """Chỗ nhớ của rows.linked."""
        return {}


def build_stand(spec: StandSpec) -> Stand:
    side = spec.seats_per_side * spec.seat_width + 0.1
    block = spec.aisle_width + 2 * side + 0.4
    width = block * spec.aisles
    depth = spec.concourse_depth

    parts = [box(0, -depth, width, 0)]
    aisles, seats = [], []
    for a in range(spec.aisles):
        cx = block * (a + 0.5)
        left, right = cx - spec.aisle_width / 2, cx + spec.aisle_width / 2
        stairs = box(left, 0, right, spec.rows * spec.row_depth)
        aisles.append(stairs)
        parts.append(box(left, -0.1, right, spec.rows * spec.row_depth))
        for r in range(spec.rows):
            y = r * spec.row_depth
            parts.append(box(left - side, y + 0.425 - spec.row_clear / 2,
                             right + side, y + 0.425 + spec.row_clear / 2))
            for s in range(spec.seats_per_side):
                offset = spec.seat_width * (s + 0.5)
                seats += [(left - offset, y + 0.425), (right + offset, y + 0.425)]

    half = spec.door_width / 2
    exits = {}
    for d in range(spec.doors):
        x = width * (d + 0.5) / spec.doors
        parts.append(box(x - half, -depth - 1.5, x + half, -depth + 0.1))
        exits[str(d + 1)] = box(x - half, -depth - 1.5, x + half, -depth - 1.0)
    return Stand(unary_union(parts), aisles, seats, exits, width, depth)

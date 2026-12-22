"""Tao mat bang 2D cua mot khan dai tu thong so (don vi: met)."""
from dataclasses import dataclass
from functools import cached_property

from shapely import Polygon, box, unary_union


@dataclass(frozen=True)
class StandSpec:
    rows: int = 10
    aisles: int = 4
    seats_per_side: int = 6  # so ghe moi ben cua mot loi di, trong mot hang
    seat_width: float = 0.5
    row_depth: float = 0.8
    row_clear: float = 0.55  # phan di lai duoc cua hang ghe
    aisle_width: float = 1.2
    concourse_depth: float = 5.0  # hanh lang phia duoi khan dai
    doors: int = 4  # chia deu tren tuong ngoai cua hanh lang
    door_width: float = 1.2


@dataclass(frozen=True)
class Stand:
    walkable: Polygon
    aisles: list[Polygon]  # cau thang: di cham
    seats: list[tuple[float, float]]
    exits: dict[str, Polygon]
    width: float
    depth: float  # do sau hanh lang
    # moi loi bac i co duong ham rieng ra cua i + 1; muon doi cua phai di ngang hang ghe
    tunnels: bool = False

    @cached_property
    def lanes(self) -> list[float]:
        """Truc giua cua tung loi bac."""
        return [a.centroid.x for a in self.aisles]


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

"""Chạy một phương án sơ tán khán đài: đổi khán đài sang định dạng chung rồi giao cho lõi (core.py).

Nhận: Stand, phương án, seed. Trả: file quỹ đạo của một lượt."""
from collections.abc import Callable
from pathlib import Path

import numpy as np

from .audience import PARAMS, Person, by_share
from .movement.core import DT, RADIUS, SCALE, TIME_GAP, WALL_PUSH, Result
from .movement.core import run as run_place
from .layout.from_stand import to_place
from .analysis.hotspots import row_levels
from .incidents.fire import Escape, Fire
from .incidents.incident import Guide, Incident
from .incidents.rerouting import choose_doors
from .incidents.several import Several, part_of
from .incidents.signs import guide_wells
from .movement.squeezing import JAM_TIME
from .layout.stand import Stand
from .layout.wheelchair import add_chairs
from .layout.zones import door_widths

WALK_SPEED = PARAMS["toc_do_chung"][0]


def run(stand: Stand, open_exits: list[str], out: Path, reroute: bool = False,
        seed: int = 1, limit: float = 900, radius: float = RADIUS,
        time_gap: float = TIME_GAP, react: bool = True, stall: float = 90,
        wall: float = WALL_PUSH, dt: float = DT, plan: dict[str, str] | None = None,
        people: int | None = None, audience: list[Person] | None = None,
        scale: float = SCALE, incident: Incident | Fire | list[Incident | Fire] | None = None,
        params: dict | None = None, way: str = "len", chair_speed: float | None = None, chairs: int | None = None,
        on_progress: Callable[[float, int], None] | None = None) -> Result:
    """plan: {khu: cửa} theo phiếu phân luồng; khu không có trong phiếu đi cửa gần nhất.
    people: số khán giả, chọn ngẫu nhiên trong các ghế; bỏ trống = kín ghế.
    audience: danh sách khán giả có nhóm và người đi cùng, thay cho people.
    incident: vật rơi chặn một khoảng lối bậc, hoặc vùng cháy, lúc đang chạy. Nhiều chỗ thì đưa danh sách.
    params, way: xem to_place.
    chair_speed: mọi xe lăn đi đúng tốc độ này, bỏ trống thì rút theo tài liệu.
    chairs: số xe lăn có mặt, bỏ trống thì đầy khoang.
    scale: 1 = không phóng to, chỉ dùng để đối chiếu."""
    if unknown := set((plan or {}).values()) - set(open_exits):
        raise ValueError(f"Phieu phan luong dung cua khong mo: {sorted(unknown)}")
    rng = np.random.default_rng(seed)
    seats = stand.seats
    if audience is not None:
        if reroute and stand.tunnels:
            raise ValueError("Khán đài có hầm riêng không đổi cửa được sau khi vào lối bậc")
    elif people is not None and people < len(seats):
        picked = sorted(rng.choice(len(seats), people, replace=False))
        seats = [seats[i] for i in picked]
    if stand.bays and audience is None:  # có xe lăn thì khán giả cũng phải chia nhóm
        audience = by_share(stand, None if people is None or people >= len(stand.seats) else [int(i) for i in picked])
    place = to_place(stand, open_exits, audience, seats, plan, params, way)
    if stand.bays:
        place = add_chairs(place, stand, seed, chair_speed, chairs)
    guide = None
    if isinstance(incident, list):
        guide = Several(place, [part_of(stand, h) for h in incident], [float(v) for v in row_levels(stand)], np.random.default_rng(seed + 10_000))
    elif isinstance(incident, Fire):
        guide = Escape(stand, incident, place)
    elif incident and stand.wells:
        guide = guide_wells(stand, incident, place, np.random.default_rng(seed + 10_000))
    elif incident:
        guide = Guide(stand, incident, np.random.default_rng(seed + 10_000), open_exits)
    doors = {d: (stand.exits[d].centroid.x, -stand.depth) for d in open_exits}
    widths = door_widths(stand)

    def change(agents, rng):
        # đã bước vào lối cửa thì không quay lại nữa
        inside = {a: (p, d) for a, (p, d) in agents.items() if p[1] > -stand.depth}
        return choose_doors(inside, doors, widths, WALK_SPEED, can_switch=lambda p: p[1] <= 0, rng=rng)

    return run_place(
        place, out, rng, limit=limit, radius=radius, time_gap=time_gap,
        react=react, stall=stall, wall=wall, dt=dt, scale=scale, jam=JAM_TIME,
        change_goal=change if reroute else None, on_progress=on_progress,
        incident=guide)

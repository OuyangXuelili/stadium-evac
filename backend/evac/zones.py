"""Chia khan dai thanh khu va de xuat khu nao di cua nao.

Moi khu la nua duoi hoac nua tren cua mot cau thang, vi du "2-duoi". Chia nhu vay de
nhan vien co the huong dan bang loa hoac bien bao: "cau thang 2, cac hang tren, di cua 3".
"""
from collections import Counter

from .rerouting import FLOW_PER_METRE, walk_distance
from .stand import Stand

WALK_SPEED = 1.2


def _aisle(stand: Stand, x: float) -> int:
    return min(range(len(stand.aisles)), key=lambda i: abs(stand.aisles[i].centroid.x - x))


def zone_of(stand: Stand, x: float, y: float) -> str:
    i = _aisle(stand, x)
    _, low, _, high = stand.aisles[i].bounds
    return f"{i + 1}-{'duoi' if y < (low + high) / 2 else 'tren'}"


def zone_sizes(stand: Stand) -> dict[str, int]:
    return dict(sorted(Counter(zone_of(stand, x, y) for x, y in stand.seats).items()))


def door_widths(stand: Stand) -> dict[str, float]:
    return {d: e.bounds[2] - e.bounds[0] for d, e in stand.exits.items()}


def nearest_plan(stand: Stand, open_exits: list[str]) -> dict[str, str]:
    return {z: min(open_exits, key=lambda d: _walk(stand, z, d)) for z in zone_sizes(stand)}


def _walk(stand: Stand, zone: str, door: str) -> float:
    foot = stand.aisles[int(zone.split("-")[0]) - 1].centroid.x
    return walk_distance((foot, 0), (stand.exits[door].centroid.x, -stand.depth))


def suggest_plan(stand: Stand, open_exits: list[str]) -> dict[str, str]:
    """Uoc tinh nhanh de tim mot cach chia tot; mo phong moi la buoc cho ra con so.

    Giam dan hang cho dai nhat bang cach chuyen tung khu hoac doi cho hai khu. Thoi gian
    moi cua = xep hang + quang duong xa nhat; neu bang nhau thi chon cach di bo it hon.
    """
    size = zone_sizes(stand)
    walk = {(z, d): _walk(stand, z, d) / WALK_SPEED for z in size for d in open_exits}
    rate = {d: FLOW_PER_METRE * width for d, width in door_widths(stand).items()}

    def cost(plan):
        times = []
        for d in open_exits:
            zones = [z for z in plan if plan[z] == d]
            if zones:
                times.append(sum(size[z] for z in zones) / rate[d] + max(walk[z, d] for z in zones))
        return [round(t, 6) for t in sorted(times, reverse=True)], sum(size[z] * walk[z, plan[z]] for z in plan)

    plan = nearest_plan(stand, open_exits)
    best = cost(plan)
    while True:
        options = [plan | {z: d} for z in plan for d in open_exits if d != plan[z]]
        options += [plan | {a: plan[b], b: plan[a]} for a in plan for b in plan if a < b and plan[a] != plan[b]]
        if not options:
            return plan
        candidate = min(options, key=cost)
        if cost(candidate) >= best:
            return plan
        plan, best = candidate, cost(candidate)

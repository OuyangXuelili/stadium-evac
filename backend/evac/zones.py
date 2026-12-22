"""Chia khan dai thanh khu va de xuat khu nao di loi ra nao.

Khan dai co hanh lang chung: moi khu la nua duoi hoac nua tren cua mot loi bac ("2-duoi").
Khan dai ma moi loi bac co duong ham rieng: doi loi ra phai di ngang hang ghe, nen chia them
ben trai, ben phai loi bac ("2-trai-duoi") va khong de hai dong nguoi di nguoc chieu.
"""
from collections import Counter

from .audience import aisle_of
from .rerouting import FLOW_PER_METRE, walk_distance
from .stand import Stand

WALK_SPEED = 1.2


def zone_of(stand: Stand, x: float, y: float) -> str:
    i = aisle_of(stand, x)
    _, low, _, high = stand.aisles[i].bounds
    side = ("trai-" if x < stand.lanes[i] else "phai-") if stand.tunnels else ""
    return f"{i + 1}-{side}{'duoi' if y < (low + high) / 2 else 'tren'}"


def zone_sizes(stand: Stand, seats=None) -> dict[str, int]:
    """seats: vi tri nhung nguoi dang co mat; bo trong = kin ghe."""
    count = Counter(zone_of(stand, x, y) for x, y in stand.seats)
    if seats is not None:
        here = Counter(zone_of(stand, x, y) for x, y in seats)
        count = {z: here[z] for z in count}
    return dict(sorted(count.items()))


def door_widths(stand: Stand) -> dict[str, float]:
    return {d: e.bounds[2] - e.bounds[0] for d, e in stand.exits.items()}


def _centres(stand: Stand) -> dict[str, float]:
    xs: dict[str, list[float]] = {}
    for x, y in stand.seats:
        xs.setdefault(zone_of(stand, x, y), []).append(x)
    return {z: sum(v) / len(v) for z, v in xs.items()}


def usual_exit(stand: Stand, x: float, open_exits: list[str]) -> str:
    """Loi ra khan gia tu chon khi khong ai huong dan."""
    if stand.tunnels:
        own = str(aisle_of(stand, x) + 1)
        return own if own in open_exits else min(
            open_exits, key=lambda d: abs(stand.lanes[int(d) - 1] - x))
    foot = stand.lanes[aisle_of(stand, x)]
    return min(open_exits, key=lambda d: walk_distance((foot, 0), (stand.exits[d].centroid.x, -stand.depth)))


def nearest_plan(stand: Stand, open_exits: list[str]) -> dict[str, str]:
    return {z: usual_exit(stand, x, open_exits) for z, x in sorted(_centres(stand).items())}


def exit_choices(stand: Stand, open_exits: list[str], centres: dict[str, float] | None = None) -> dict[str, list[str]]:
    """Moi khu duoc chi di loi nao. Co ham rieng thi chi loi bac dang mo ke ben trai va ke ben
    phai: khong ai phai di vuot qua mot loi bac dang mo."""
    centres = centres or _centres(stand)
    if not stand.tunnels:
        return {z: list(open_exits) for z in sorted(centres)}
    lanes = sorted((stand.lanes[int(d) - 1], d) for d in open_exits)
    result = {}
    for z, x in sorted(centres.items()):
        left, right = [d for lane, d in lanes if lane <= x][-1:], [d for lane, d in lanes if lane > x][:1]
        result[z] = left + right
    return result


def crossing(stand: Stand, plan: dict[str, str], centres: dict[str, float] | None = None) -> bool:
    """Phieu co bat hai khu di nguoc chieu nhau trong cung hang ghe khong."""
    if not stand.tunnels:
        return False
    centres = centres or _centres(stand)
    for half in ("duoi", "tren"):
        doors = [int(plan[z]) for z in sorted((z for z in plan if z.endswith(half)), key=centres.get)]
        if doors != sorted(doors):
            return True
    return False


def suggest_plan(stand: Stand, open_exits: list[str], seats=None) -> dict[str, str]:
    """Uoc tinh nhanh de tim mot cach chia tot; mo phong moi la buoc cho ra con so.

    Giam dan hang cho dai nhat bang cach chuyen tung khu hoac doi cho hai khu. Thoi gian
    moi loi ra = xep hang + quang duong xa nhat; neu bang nhau thi chon cach di bo it hon.
    """
    size, centres = zone_sizes(stand, seats), _centres(stand)
    if stand.tunnels:  # nghen o loi bac, khong phai o vach dem trong hanh lang
        width = {d: stand.aisles[int(d) - 1].bounds[2] - stand.aisles[int(d) - 1].bounds[0] for d in open_exits}
        walk = {(z, d): abs(centres[z] - stand.lanes[int(d) - 1]) / WALK_SPEED
                for z in size for d in open_exits}
    else:
        width = door_widths(stand)
        walk = {(z, d): walk_distance((stand.lanes[aisle_of(stand, centres[z])], 0),
                                      (stand.exits[d].centroid.x, -stand.depth)) / WALK_SPEED
                for z in size for d in open_exits}

    def cost(plan):
        times = []
        for d in open_exits:
            zones = [z for z in plan if plan[z] == d]
            if zones:
                times.append(sum(size[z] for z in zones) / FLOW_PER_METRE / width[d] + max(walk[z, d] for z in zones))
        return [round(t, 6) for t in sorted(times, reverse=True)], sum(size[z] * walk[z, plan[z]] for z in plan)

    allowed = exit_choices(stand, open_exits, centres)
    plan = nearest_plan(stand, open_exits)
    best = cost(plan)
    while True:
        options = [plan | {z: d} for z in plan for d in allowed[z] if d != plan[z]]
        options += [plan | {a: plan[b], b: plan[a]} for a in plan for b in plan
                    if a < b and plan[a] != plan[b] and plan[b] in allowed[a] and plan[a] in allowed[b]]
        options = [o for o in options if not crossing(stand, o, centres)]
        if not options:
            return plan
        candidate = min(options, key=cost)
        if cost(candidate) >= best:
            return plan
        plan, best = candidate, cost(candidate)

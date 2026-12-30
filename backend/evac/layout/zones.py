"""Chia khán đài thành khu và đề xuất khu nào đi lối ra nào.

Khán đài có hành lang chung: mỗi khu là nửa dưới hoặc nửa trên của một lối bậc ("2-duoi").
Khán đài mà mỗi lối bậc có đường hầm riêng: đổi lối ra phải đi ngang hàng ghế, nên chia thêm
bên trái, bên phải lối bậc ("2-trai-duoi") và không để hai dòng người đi ngược chiều.

Nhận: Stand, lối mở, ghế có người. Trả: khu của từng ghế, phiếu đề xuất."""
from collections import Counter

from ..audience import PARAMS, aisle_of
from ..incidents.rerouting import FLOW_PER_METRE, walk_distance
from .rows import linked
from .stand import Stand

WALK_SPEED = PARAMS["toc_do_chung"][0]


def zone_of(stand: Stand, x: float, y: float) -> str:
    i = aisle_of(stand, x)
    _, low, _, high = stand.aisles[i].bounds
    side = ("trai-" if x < stand.lanes[i] else "phai-") if stand.tunnels else ""
    return f"{i + 1}-{side}{'duoi' if y < (low + high) / 2 else 'tren'}"


def zone_sizes(stand: Stand, seats=None) -> dict[str, int]:
    """seats: vị trí những người đang có mặt; bỏ trống = kín ghế."""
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
    """Lối ra khán giả tự chọn khi không ai hướng dẫn."""
    if stand.tunnels:
        own = str(aisle_of(stand, x) + 1)
        return own if own in open_exits else min(
            open_exits, key=lambda d: abs(stand.lanes[int(d) - 1] - x))
    foot = stand.lanes[aisle_of(stand, x)]
    return min(open_exits, key=lambda d: walk_distance((foot, 0), (stand.exits[d].centroid.x, -stand.depth)))


def nearest_plan(stand: Stand, open_exits: list[str]) -> dict[str, str]:
    return {z: usual_exit(stand, x, open_exits) for z, x in sorted(_centres(stand).items())}


def exit_choices(stand: Stand, open_exits: list[str], centres: dict[str, float] | None = None) -> dict[str, list[str]]:
    """Mỗi khu được chỉ đi lối nào. Có hầm riêng thì chỉ lối bậc đang mở kề bên trái và kề bên
    phải: không ai phải đi vượt qua một lối bậc đang mở. Hàng ghế không nối sang lối nào thì bỏ lối đó, trừ khi không còn lối nào khác."""
    centres = centres or _centres(stand)
    if not stand.tunnels:
        return {z: list(open_exits) for z in sorted(centres)}
    lanes = sorted((stand.lanes[int(d) - 1], d) for d in open_exits)
    result = {}
    for z, x in sorted(centres.items()):
        left, right = [d for lane, d in lanes if lane <= x][-1:], [d for lane, d in lanes if lane > x][:1]
        own = int(z.split("-")[0]) - 1
        level = stand.aisles[own].bounds[3] * (0.25 if z.endswith("duoi") else 0.75)
        across = [d for d in left + right if linked(stand, own, int(d) - 1, level)]
        result[z] = across or ([str(own + 1)] if str(own + 1) in open_exits else left + right)
    return result


def crossing(stand: Stand, plan: dict[str, str], centres: dict[str, float] | None = None) -> bool:
    """Phiếu có bắt hai khu đi ngược chiều nhau trong cùng hàng ghế không."""
    if not stand.tunnels:
        return False
    centres = centres or _centres(stand)
    for half in ("duoi", "tren"):
        doors = [int(plan[z]) for z in sorted((z for z in plan if z.endswith(half)), key=centres.get)]
        if doors != sorted(doors):
            return True
    return False


def suggest_plan(stand: Stand, open_exits: list[str], seats=None) -> dict[str, str]:
    """Ước tính nhanh để tìm một cách chia tốt; mô phỏng mới là bước cho ra con số.

    Giảm dần hàng chờ dài nhất bằng cách chuyển từng khu hoặc đổi chỗ hai khu. Thời gian
    mỗi lối ra = xếp hàng + quãng đường xa nhất; nếu bằng nhau thì chọn cách đi bộ ít hơn.
    """
    size, centres = zone_sizes(stand, seats), _centres(stand)
    if stand.tunnels:  # nghẽn ở lối bậc, không phải ở vạch đếm trong hành lang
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

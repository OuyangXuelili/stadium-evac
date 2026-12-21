"""Quy tac tu doi sang cua it dong hon.

Moi nguoi uoc tinh thoi gian ra tung cua = thoi gian di bo + thoi gian xep hang,
roi doi cua neu loi ro ret. Gia dinh: ai cung nhin thay hang cho o moi cua.
"""
import math

FLOW_PER_METRE = 1.25  # nguoi/giay/met cua, dung de uoc tinh thoi gian xep hang
MIN_GAIN = 4.0  # giay, loi it hon thi khong doi (tranh doi qua doi lai)


def walk_distance(pos, door) -> float:
    x, y = pos
    # nguoi con tren cau thang phai xuong het cau thang (y = 0) truoc
    return max(y, 0) + math.hypot(x - door[0], min(y, 0) - door[1])


def choose_doors(agents, doors, door_width, speed, can_switch, rng) -> dict[int, str]:
    """agents: {id: (vi tri, cua hien tai)}; tra ve nhung nguoi nen doi: {id: cua moi}.
    door_width: be rong chung, hoac {cua: be rong}."""
    dist = {a: {d: walk_distance(p, xy) for d, xy in doors.items()} for a, (p, _) in agents.items()}
    target = {a: d for a, (_, d) in agents.items()}
    widths = door_width if isinstance(door_width, dict) else dict.fromkeys(doors, door_width)
    changes = {}
    order = [a for a in agents if can_switch(agents[a][0])]
    rng.shuffle(order)
    # xet lan luot va cap nhat hang cho ngay, de khong ca dam cung chay sang mot cua
    for a in order:
        cost = {}
        for d in doors:
            ahead = sum(1 for o, t in target.items() if t == d and o != a and dist[o][d] < dist[a][d])
            cost[d] = max(dist[a][d] / speed, ahead / (FLOW_PER_METRE * widths[d]))
        best = min(cost, key=cost.get)
        if cost[target[a]] - cost[best] > MIN_GAIN:
            target[a] = changes[a] = best
    return changes

"""Quy tắc tự đổi sang cửa ít đông hơn.

Mỗi người ước tính thời gian ra từng cửa = thời gian đi bộ + thời gian xếp hàng,
rồi đổi cửa nếu lợi rõ rệt. Giả định: ai cũng nhìn thấy hàng chờ ở mọi cửa.

Nhận: vị trí người, hàng chờ ở từng cửa. Trả: người nào đổi sang cửa nào."""
import math

FLOW_PER_METRE = 1.25  # người/giây/mét cửa, dùng để ước tính thời gian xếp hàng
MIN_GAIN = 4.0  # giây, lợi ít hơn thì không đổi (tránh đổi qua đổi lại)


def walk_distance(pos, door) -> float:
    x, y = pos
    # người còn trên cầu thang phải xuống hết cầu thang (y = 0) trước
    return max(y, 0) + math.hypot(x - door[0], min(y, 0) - door[1])


def choose_doors(agents, doors, door_width, speed, can_switch, rng) -> dict[int, str]:
    """agents: {id: (vị trí, cửa hiện tại)}; trả về những người nên đổi: {id: cửa mới}.
    door_width: bề rộng chung, hoặc {cửa: bề rộng}."""
    dist = {a: {d: walk_distance(p, xy) for d, xy in doors.items()} for a, (p, _) in agents.items()}
    target = {a: d for a, (_, d) in agents.items()}
    widths = door_width if isinstance(door_width, dict) else dict.fromkeys(doors, door_width)
    changes = {}
    order = [a for a in agents if can_switch(agents[a][0])]
    rng.shuffle(order)
    # xét lần lượt và cập nhật hàng chờ ngay, để không cả đám cùng chạy sang một cửa
    for a in order:
        cost = {}
        for d in doors:
            ahead = sum(1 for o, t in target.items() if t == d and o != a and dist[o][d] < dist[a][d])
            cost[d] = max(dist[a][d] / speed, ahead / (FLOW_PER_METRE * widths[d]))
        best = min(cost, key=cost.get)
        if cost[target[a]] - cost[best] > MIN_GAIN:
            target[a] = changes[a] = best
    return changes

"""Khán đài này cần bao nhiêu camera, đặt ở đâu, và số camera sẽ đếm được khi mô phỏng.

Hai loại camera, mỗi loại một việc:
- đếm: nhìn thẳng xuống miệng hầm, cho số người ra ở từng lối. Đây là số đưa vào web.
- bao quát: treo phía trên hàng 1, nhìn xuống ghế, để thấy chỗ ùn.

Nguồn: bề rộng vùng đếm theo sổ tay AXIS P8815-2 (treo cao 3 m: rộng 3,06 m); 25 điểm ảnh/m là mức
"phát hiện có người" của IEC 62676-4:2014. Độ cao treo camera bao quát là giả định, vì hồ sơ của
khán đài không ghi trần cao bao nhiêu.

Nhận: mặt bằng, quỹ đạo. Trả: số camera, chỗ đặt, số đếm được theo thời gian."""
import math

import numpy as np
from shapely import LineString

from ..layout.stand import Stand
from .hotspots import row_levels

COUNTER_WIDTH = 3.06  # m
COUNTER_HEIGHT = 3.0
COUNT_LINE = 2.0  # m dưới chân khán đài: chỗ hầm hẹp nhất, ai ra cũng phải qua
VIEW_HEIGHT = 5.5  # m so với hàng 1, giả định
VIEW_ANGLE = 90  # độ, góc nhìn ngang
PIXELS = 2688  # điểm ảnh ngang, camera 4 MP
PIXEL_NEED = 25  # điểm ảnh/m
HEAD = 1.7  # m, đỉnh đầu người đứng
SEE_HEAD = 0.15  # m phần đầu phải thấy được phía sau người hàng trước
MISS = 0.01  # giả định: camera đếm sót 1% số người đi qua


def view_range(stand: Stand) -> float:
    """Nhìn rõ được bao xa: lấy số nhỏ hơn giữa đủ điểm ảnh và không bị đầu người hàng trước che."""
    sharp = PIXELS / (2 * PIXEL_NEED * math.tan(math.radians(VIEW_ANGLE / 2)))
    levels = row_levels(stand)
    pitch = float(np.median(np.diff(levels))) if len(levels) > 1 else 0.8
    return min(sharp, pitch * (VIEW_HEIGHT - HEAD) / SEE_HEAD)


def _gates(stand: Stand) -> dict[str, tuple[float, float, float]]:
    """{lối: (giữa, bề rộng, y)} tại vạch đếm. Lối phẳng của khoang xe lăn n mang mã XLn, để số của lối bậc không lệch."""
    if not stand.tunnels:
        return {d: ((b := e.bounds)[0] / 2 + b[2] / 2, b[2] - b[0], -stand.depth) for d, e in stand.exits.items()}
    if stand.wells:
        return {str(k): (w.x, w.width, w.wall) for k, w in enumerate(stand.wells, 1)}
    x0, _, x1, _ = stand.walkable.bounds
    cut = stand.walkable.intersection(LineString([(x0 - 1, -COUNT_LINE), (x1 + 1, -COUNT_LINE)]))
    spans = sorted((g.bounds[0], g.bounds[2]) for g in getattr(cut, "geoms", [cut]))
    lanes = {f"XL{n}": b["lane"] + b["lane_width"] / 2 for n, b in enumerate(stand.bays, 1)}
    found, stairs = {}, 0
    for a, b in spans:
        code = next((name for name, x in lanes.items() if a <= x <= b), None)
        stairs += code is None
        found[code or str(stairs)] = (a + b) / 2, b - a, -COUNT_LINE
    return found


def _seen(points: np.ndarray, x: float, y: float, heading: float, reach: float) -> np.ndarray:
    d = points - (x, y)
    off = np.degrees(np.arctan2(d[:, 1], d[:, 0])) - heading
    return (np.hypot(*d.T) <= reach) & (np.abs((off + 180) % 360 - 180) <= VIEW_ANGLE / 2)


def place(stand: Stand) -> dict:
    """Danh sách camera và mức phủ. Camera bao quát chọn dần: mỗi lần lấy vị trí thấy thêm nhiều ghế nhất."""
    cameras = []
    for door, (x, width, y) in _gates(stand).items():
        n = math.ceil(width / COUNTER_WIDTH)
        for k in range(n):
            cameras.append({"id": (door if door.startswith("XL") else f"D{door}") + (f".{k + 1}" if n > 1 else ""), "kind": "count", "door": door,
                            "at": [round(x - width / 2 + width * (k + 0.5) / n, 2), round(y, 2)],
                            "height": COUNTER_HEIGHT, "heading": None, "reach": COUNTER_WIDTH / 2,
                            "width": round(width, 2)})
    seats = np.array(stand.seats, float)
    reach, (x0, x1) = view_range(stand), (seats[:, 0].min(), seats[:, 0].max())
    spots = [(x, -0.3, h) for x in np.linspace(x0, x1, max(2, round(x1 - x0) + 1)) for h in range(30, 151, 15)]
    views = np.array([_seen(seats, *s, reach) for s in spots])
    times = np.zeros(len(seats), int)
    while (gain := (views & (times == 0)).sum(axis=1)).max() > 0:
        best = int(gain.argmax())
        times += views[best]
        x, y, h = spots[best]
        cameras.append({"id": f"Q{sum(c['kind'] == 'view' for c in cameras) + 1}", "kind": "view", "door": None,
                        "at": [round(float(x), 2), y], "height": VIEW_HEIGHT, "heading": h,
                        "reach": round(reach, 1), "seats": int(views[best].sum())})
        if (times > 0).mean() >= 0.995:
            break
    blind = seats[times == 0]
    return {"cameras": cameras, "count": sum(c["kind"] == "count" for c in cameras),
            "view": sum(c["kind"] == "view" for c in cameras), "angle": VIEW_ANGLE,
            "covered": float((times > 0).mean()), "twice": float((times > 1).mean()),
            "blind": blind.round(2).tolist()}


def crossings(stand: Stand, frame, person, x, y, fps: float) -> tuple[dict[int, float], dict[int, str]]:
    """Mỗi người qua vạch đếm lúc nào, ở lối nào. Người chưa qua vạch thì không có tên."""
    frame, person, x, y = map(np.asarray, (frame, person, x, y))
    gates = _gates(stand)
    line = -COUNT_LINE if stand.tunnels else -stand.depth + 0.5  # cách cửa nửa mét để không lỡ khung hình cuối
    below = np.flatnonzero(y <= line)
    if stand.wells:  # đã xuống quá phần mở của một cầu thang
        below = np.flatnonzero(np.any([(np.abs(x - w.x) <= w.width / 2) & (y >= w.wall) & (y <= w.back) for w in stand.wells], axis=0))
    below = below[np.argsort(frame[below], kind="stable")]
    ids, first = np.unique(person[below], return_index=True)
    when, door_of = {}, {}
    for i, k in zip(ids, below[first]):
        when[int(i)] = float(frame[k] / fps)
        door_of[int(i)] = min(gates, key=lambda d: abs(gates[d][0] - x[k]))
    return when, door_of


def readings(stand: Stand, crossed: dict[int, float], door_of: dict[int, str], step: float = 10.0,
             miss: float = MISS, seed: int = 1) -> dict:
    """Số camera đếm sẽ báo khi mô phỏng: cộng dồn mỗi `step` giây ở từng lối, kèm số thật để đối chiếu."""
    rng = np.random.default_rng(seed)
    last = max(crossed.values(), default=0.0)
    ticks = np.arange(step, last + step, step)
    real, seen = {}, {}
    for door in _gates(stand):
        times = np.sort([t for a, t in crossed.items() if door_of[a] == door])
        caught = times[rng.random(len(times)) >= miss]
        real[door] = np.searchsorted(times, ticks, side="right").tolist()
        seen[door] = np.searchsorted(caught, ticks, side="right").tolist()
    total, counted = len(crossed), sum(v[-1] for v in seen.values()) if len(ticks) else 0
    return {"step": step, "miss": miss, "real": real, "seen": seen, "total": total, "counted": counted,
            "gap": (counted - total) / total if total else 0.0}

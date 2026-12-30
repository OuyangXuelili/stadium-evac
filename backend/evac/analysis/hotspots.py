"""Tìm chỗ ùn của mặt bằng.

Chỗ ùn là lối bậc bị nghẽn: phía sau nó luôn có hàng người đứng yên. Hàng ghế phải chờ lâu chỉ là
hậu quả, nên được liệt kê riêng để biết khán giả nào chịu thiệt nhất. Có người kẹt lại ở đâu thì chỗ đó
cũng là chỗ ùn. Các ngưỡng dưới đây do nhóm đề xuất, chưa có tiêu chuẩn nào quy định.

Nhận: quỹ đạo của các lượt. Trả: chỗ ùn, số người, thời gian ùn."""
import numpy as np

from ..layout.stand import Stand
from ..layout.zones import zone_of

QUEUE = 5  # người cùng đứng yên trong một chỗ thì gọi là có hàng chờ
DEAD = 60.0  # giây có hàng chờ liên tục: từ mức này gọi là chỗ ùn
BREAK = 5.0  # giây hàng chờ tan ra rồi tụ lại, vẫn tính là liên tục
FOOT = 2.0  # mét cuối của lối bậc, sát hành lang
SECTION = 5  # số hàng ghế gộp thành một đoạn lối bậc


def row_levels(stand: Stand) -> np.ndarray:
    """Tung độ của từng hàng ghế, hàng 1 gần lối ra nhất."""
    ys = np.unique(np.round([y for _, y in stand.seats], 2))
    return ys[np.insert(np.diff(ys) > 0.2, 0, True)]


def places(stand: Stand, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Mã chỗ của từng vị trí."""
    lanes, levels = np.array(stand.lanes), row_levels(stand)
    near = np.abs(x[:, None] - lanes).argmin(axis=1)
    half = np.array([(b[2] - b[0]) / 2 for b in (a.bounds for a in stand.aisles)])[near]
    row = np.abs(y[:, None] - levels).argmin(axis=1)
    code = np.empty(len(x), dtype=object)
    on_stairs = (y > 0) & (np.abs(x - lanes[near]) <= half + 0.05)
    for k, w in enumerate(stand.wells):  # hai lối phụ cũng là lối bậc
        on_stairs |= (near == k) & (y > w.mouth) & (y <= w.landing) & (np.abs(x - w.x) <= w.outer + 0.05)
    end = -stand.depth * 0.7 if stand.tunnels else 0.0  # hầm dài khoảng 70% từ khán đài tới vạch cửa
    for i in range(len(lanes)):
        here = near == i
        if not stand.wells:
            code[here & on_stairs & (y <= FOOT)] = f"chan-{i + 1}"
        for s in range(0, len(levels), SECTION):
            code[here & on_stairs & ((y > FOOT) | bool(stand.wells)) & (row // SECTION == s // SECTION)] = f"bac-{i + 1}-{s + 1}-{min(s + SECTION, len(levels))}"
        code[here & (y <= 0) & (y > end)] = f"ham-{i + 1}"
        if stand.wells:
            w = stand.wells[i]
            code[here & (y > w.mouth) & (y <= w.back) & (np.abs(x - w.x) <= w.width / 2 + 0.05)] = f"thang-{i + 1}"
    code[y <= end] = "hanh-lang"
    for i in np.flatnonzero((y > 0) & ~on_stairs):
        code[i] = "ghe-" + zone_of(stand, x[i], y[i])
    return code


def label(code: str) -> str:
    kind, *rest = code.split("-")
    if kind == "loi":
        return f"Lối bậc {rest[0]}"
    if kind == "chan":
        return f"Chân lối bậc {rest[0]}"
    if kind == "bac":
        return f"Lối bậc {rest[0]}, hàng {rest[1]} đến {rest[2]}"
    if kind == "ham":
        return f"Đường hầm {rest[0]}"
    if kind == "thang":
        return f"Cầu thang {rest[0]}"
    if kind == "ghe":
        side = {"trai": "bên trái, ", "phai": "bên phải, "}.get(rest[1], "")
        return f"Hàng ghế khối {rest[0]}, {side}nửa {'gần' if rest[-1] == 'duoi' else 'xa'} lối ra"
    return "Hành lang"


def longest(busy: np.ndarray, fps: float) -> tuple[float, float]:
    """(thời gian liên tục dài nhất, lúc bắt đầu), tính bằng giây."""
    frames = np.flatnonzero(busy)
    if not len(frames):
        return 0.0, 0.0
    cut = np.flatnonzero(np.diff(frames) > BREAK * fps) + 1
    runs = np.split(frames, cut)
    best = max(runs, key=lambda r: r[-1] - r[0])
    return float((best[-1] - best[0] + 1) / fps), float(best[0] / fps)


def find(stand: Stand, frame, x, y, waiting, fps: float, stuck_at=(), crossed=None) -> list[dict]:
    """waiting: 1 nếu người đó đang đứng yên. stuck_at: vị trí người còn kẹt khi lượt chạy dừng.
    crossed: {lối ra: [giây từng người qua vạch đếm]}, để tính lối bậc cho qua mấy người mỗi giây."""
    frame, x, y = np.asarray(frame, int), np.asarray(x, float), np.asarray(y, float)
    still = np.asarray(waiting) == 1
    frame, x, y = frame[still], x[still], y[still]
    left = {}
    if len(stuck_at):
        for code in places(stand, *np.array(stuck_at, float).T):
            left[code] = left.get(code, 0) + 1
    code = places(stand, x, y) if len(x) else np.array([], dtype=object)
    lanes = np.array(stand.lanes)
    near = np.abs(x[:, None] - lanes).argmin(axis=1) if len(x) else np.array([], int)
    result = []

    def add(name, here, at):
        size = np.bincount(frame[here], minlength=1)
        lasting, start = longest(size >= QUEUE, fps)
        result.append({"place": name, "wait": float(here.sum() / fps), "queue": int(size.max()),
                       "lasting": lasting, "start": start, "stuck": left.get(name, 0),
                       "at": [round(float(v), 2) for v in at], "flow": None, "last": None})
        return result[-1]

    end = -stand.depth * 0.7 if stand.tunnels else 0.0
    for i, lane in enumerate(lanes):  # mọi người đứng chờ quanh lối bậc này
        found = add(f"loi-{i + 1}", (near == i) & (y > end), (lane, stand.wells[i].mouth if stand.wells else 0.6))
        times = np.sort((crossed or {}).get(str(i + 1), []))
        if stand.tunnels and len(times) >= 10:
            a, b = int(len(times) * 0.1), int(len(times) * 0.9)  # bỏ lúc mới bắt đầu và lúc vãn người
            found["flow"] = float((b - a) / (times[b] - times[a])) if times[b] > times[a] else None
            found["last"] = float(times[-1])
    for name in sorted(set(code) | set(left)):
        here = code == name
        add(name, here, (x[here].mean(), y[here].mean()) if here.any() else stuck_at[0])
    return sorted(result, key=lambda h: (-h["stuck"], not h["place"].startswith("loi"), -h["wait"]))


def combine(each: list[list[dict]]) -> list[dict]:
    """Gộp nhiều lượt. Chỗ không xuất hiện trong một lượt thì lượt đó tính là 0."""
    n, seen = len(each), {}
    for run in each:
        for h in run:
            seen.setdefault(h["place"], []).append(h)
    result = []
    for name, found in seen.items():
        lane = name.startswith("loi")
        slow = sum(h["lasting"] >= DEAD for h in found)
        stuck = sum(h["stuck"] > 0 for h in found)
        flow, last = ([h[k] for h in found if h.get(k) is not None] for k in ("flow", "last"))
        result.append({
            "place": name, "label": label(name), "lane": lane, "runs": n, "slow_runs": slow,
            # phải lặp lại ở ít nhất 8 trong 10 lượt, không phải do một lượt xui
            "dead": stuck > 0 or (lane and slow >= 0.8 * n),
            "wait": sum(h["wait"] for h in found) / n,
            "queue": max(h["queue"] for h in found),
            "lasting": sum(h["lasting"] for h in found) / n,
            "stuck": sum(h["stuck"] for h in found),
            "flow": sum(flow) / len(flow) if flow else None,
            "last": sum(last) / len(last) if last else None,
            "at": [round(sum(h["at"][k] for h in found) / len(found), 2) for k in (0, 1)],
        })
    return sorted(result, key=lambda h: (-h["stuck"], not h["dead"], not h["lane"], -h["wait"]))

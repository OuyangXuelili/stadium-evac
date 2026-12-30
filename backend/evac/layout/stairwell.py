"""Khán đài có cầu thang đi xuống nằm giữa các hàng ghế, mỗi lối bậc một cầu thang.

Trục y tính từ hàng thấp nhất, sát sân, lên hàng cao nhất. Người ngồi dưới miệng cầu thang đi lên rồi
vào cầu thang. Người ngồi trên thì đi xuống, vòng qua lối phụ bên cạnh cầu thang rồi mới vào miệng.
Các số đo (mét) nằm trong mô tả mặt bằng:

    {"width": bề ngang, "top": chiều sâu, "row_clear": lối đi trong hàng, "seats": [[x, y], ...],
     "stairs": [{"x": trục, "aisle": bề rộng lối bậc, "width": lòng cầu thang, "side": bề rộng lối phụ,
                 "mouth": miệng, "wall": hết phần mở hai bên, "back": đáy, "landing": hết chỗ rẽ phía trên}, ...],
     "rear": {"width": lòng hầm, "length": dài hầm, "hall": bề sâu hành lang}}

"rear" có khi đầu trên mỗi lối bậc còn một đường hầm ra hành lang phía sau. Đó là lối dự phòng, bình thường không chia ai vào.

Nhận: vị trí và kích thước cầu thang. Trả: điểm, đoạn và đường đi của từng ghế."""
from dataclasses import dataclass

from shapely import LineString, Point, Polygon, STRtree, box, unary_union

from .place import Dich, Diem, Doan, ring

SEAT_SIDE = 0.35  # mét từ tâm ghế ngoài cùng tới mép hàng
GOAL = 0.7  # mét cuối cầu thang: bước vào đây là đã ra khỏi khán đài
REAR_DOOR = 3.4  # mét, bề rộng vạch tính giờ ở hành lang, như các khu ghế thường
CLEAR = 0.7  # mét trống trước đích: còn đang ở trên bậc mà vào đích thì JuPedSim báo lỗi


@dataclass(frozen=True)
class Well:
    x: float
    aisle: float
    width: float
    side: float
    mouth: float
    wall: float
    back: float
    landing: float

    @property
    def inner(self) -> float:
        """Từ trục tới mép trong của lối phụ."""
        return self.width / 2 + 0.165  # bề dày tường và lan can

    @property
    def outer(self) -> float:
        return self.inner + self.side

    def beside(self, side: int) -> float:
        return self.x + side * (self.inner + self.outer) / 2

    def level(self, y: float) -> str:
        """Hàng ghế ở độ cao y gặp phần nào của cầu thang."""
        return "duoi" if y <= self.mouth else "mieng" if y <= self.wall else "canh" if y <= self.landing else "tren"


def wells_from(spec: dict) -> tuple[Well, ...]:
    return tuple(sorted((Well(**w) for w in spec["stairs"]), key=lambda w: w.x))


def spans(wells, width: float, y: float) -> list[tuple[float, float]]:
    """Các đoạn có ghế ở độ cao y, bỏ lối bậc, cầu thang và lối phụ."""
    cuts = [0.0]
    for w in wells:
        half = w.outer if w.mouth - 0.1 < y < w.landing else w.aisle / 2
        cuts += [w.x - half, w.x + half]
    cuts.append(width)
    return list(zip(cuts[::2], cuts[1::2]))


def levels_of(seats) -> list[float]:
    out: list[list[float]] = []
    for y in sorted(y for _, y in seats):
        if not out or y - out[-1][0] > 0.2:
            out.append([])
        out[-1].append(y)
    return [sum(v) / len(v) for v in out]


def problems(spec: dict, wells) -> str | None:
    if not 1 <= len(wells) <= 2:
        return "Khán đài kiểu này hiện chỉ hỗ trợ một hoặc hai cầu thang"
    for i, w in enumerate(wells, 1):
        if min(w.aisle, w.width, w.side) < 0.8:
            return f"Lối của cầu thang {i} hẹp hơn 0,8 m"
        if not 0 < w.mouth < w.wall < w.back - GOAL - CLEAR or not w.back < w.landing < spec["top"]:
            return f"Các mốc của cầu thang {i} không đúng thứ tự: miệng, hết phần mở, đáy, chỗ rẽ"
    edges = [0.0, *(v for w in wells for v in (w.x - w.outer, w.x + w.outer)), spec["width"]]
    if any(b <= a for a, b in zip(edges, edges[1:])):
        return "Hai cầu thang chồng nhau hoặc nằm ngoài khán đài"
    points = [Point(p) for p in spec["seats"]]
    if len(STRtree(points).query(points, "dwithin", 0.38)[0]) > len(points):
        return "Có hai ghế trùng hoặc quá sát nhau, cần ít nhất 0,4 m"
    if any(not any(a < x < b for a, b in spans(wells, spec["width"], y)) or not 0 < y < spec["top"] for x, y in spec["seats"]):
        return "Có ghế nằm trong lối đi hoặc ngoài khán đài"
    rows = levels_of(spec["seats"])
    if any(b - a < spec["row_clear"] + 0.05 for a, b in zip(rows, rows[1:])):
        return "Hai hàng ghế cách nhau quá gần, cần ít nhất 0,6 m"
    if len(wells) > 1 and not all(any(abs(y - (w.landing - 0.4)) < 0.4 for y in rows) for w in wells):
        return "Cần một hàng ghế ngang chỗ rẽ phía trên để đi sang cầu thang kia"
    return None


def floor(spec: dict, wells) -> Polygon:
    parts, width = [], spec["width"]
    for w in wells:
        half = w.aisle / 2
        parts += [box(w.x - half, 0, w.x + half, w.mouth + 0.1), box(w.x - half, w.back + 0.2, w.x + half, spec["top"]),
                  box(w.x - w.width / 2, w.mouth, w.x + w.width / 2, w.back), box(w.x - w.outer, w.mouth, w.x + w.outer, w.wall),
                  box(w.x - w.outer, w.back + 0.2, w.x + w.outer, w.landing),
                  box(w.x - w.outer, w.mouth, w.x - w.inner, w.landing), box(w.x + w.inner, w.mouth, w.x + w.outer, w.landing)]
    for y in levels_of(spec["seats"]):
        for a, b in spans(wells, width, y):
            xs = [x for x, sy in spec["seats"] if a < x < b and abs(sy - y) < 0.2]
            if not xs:
                continue
            # phía giáp lối đi thì nối liền, phía ngoài cùng thì chỉ dài tới ghế cuối
            left = max(a, min(xs) - SEAT_SIDE) if a == 0 else a - 0.02
            right = min(b, max(xs) + SEAT_SIDE) if b == width else b + 0.02
            parts.append(box(left, y - spec["row_clear"] / 2, right, y + spec["row_clear"] / 2))
    if rear := spec.get("rear"):
        end = spec["top"] + rear["length"]
        for w in wells:
            goal = rear_goal(w, spec)
            parts += [box(w.x - rear["width"] / 2, spec["top"] - 0.1, w.x + rear["width"] / 2, end + 0.1),
                      box(goal.bounds[0], end, goal.bounds[2], goal.bounds[3])]
    return unary_union(parts)


def rear_goal(w: Well, spec: dict) -> Polygon:
    """Vạch tính giờ của lối phía sau, cùng kiểu với cửa ở drawing.build_drawing."""
    line = spec["top"] + spec["rear"]["length"] + spec["rear"]["hall"]
    return box(w.x - REAR_DOOR / 2, line + 1.0, w.x + REAR_DOOR / 2, line + 1.5)


def rear_name(k: int, wells) -> str:
    """Lối phía sau của cầu thang k: đánh số tiếp sau các cầu thang."""
    return str(len(wells) + k)


def rear_network(wells, top: float, rear: dict[str, Polygon]) -> tuple[dict, dict, dict]:
    """Điểm, đoạn, đích của các lối phía sau: từ chỗ rẽ đi lên hết lối bậc, qua hầm ra hành lang."""
    points, parts, goals = {}, {}, {}
    for k, w in enumerate(wells, 1):
        name, half = rear_name(k, wells), w.aisle / 2
        points[f"sau-{k}"] = Diem((w.x, top - 0.2), 0.8)
        parts[f"sau-{k}"] = Doan(f"re-{k}", f"sau-{k}", w.aisle, "bac", ring(box(w.x - half, w.landing, w.x + half, top))["ngoai"], "len")
        goals[name] = Dich(f"sau-{k}", ring(rear[name])["ngoai"])
    return points, parts, goals


def passages(wells, top: float) -> list[Polygon]:
    """Từng lối đi của khán đài: lối bậc trên và dưới, hai lối phụ, lòng cầu thang, chỗ rẽ."""
    out = []
    for w in wells:
        half = w.aisle / 2
        out += [box(w.x - half, 0, w.x + half, w.mouth), box(w.x - half, w.landing, w.x + half, top),
                box(w.x - w.width / 2, w.wall, w.x + w.width / 2, w.back),
                box(w.x - w.outer, w.mouth, w.x + w.outer, w.wall), box(w.x - w.outer, w.back + 0.2, w.x + w.outer, w.landing),
                *(box(w.beside(s) - w.side / 2, w.wall, w.beside(s) + w.side / 2, w.back + 0.2) for s in (-1, 1))]
    return out


def goal_of(w: Well) -> Polygon:
    return box(w.x - w.width / 2, w.back - GOAL, w.x + w.width / 2, w.back)


def crosses(walkable: Polygon, wells, y: float) -> bool:
    """Ở độ cao y có đi ngang từ lối này sang lối kia được không."""
    return walkable.buffer(0.01).covers(LineString([(wells[0].x, y), (wells[-1].x, y)]))


def network(wells, top: float) -> tuple[dict, dict, dict]:
    """Điểm, đoạn và đích cho lõi."""
    points, parts, goals = {}, {}, {}
    area = lambda *b: ring(box(*b))["ngoai"]  # noqa: E731
    for k, w in enumerate(wells, 1):
        low, high, half = w.mouth + 0.4, w.landing - 0.4, w.aisle / 2
        points |= {
            f"dau-{k}": Diem((w.x, top)), f"re-{k}": Diem((w.x, high)), f"duoi-{k}": Diem((w.x, 0.0)),
            # 1 m: để hẹp hơn thì người đi sát tường không được tính là đã qua, quay lại và chặn dòng người
            f"mieng-{k}": Diem((w.x, low), 1.0), f"day-{k}": Diem((w.x, w.back - 0.5), 0.0)}
        parts |= {
            f"tren-{k}": Doan(f"dau-{k}", f"re-{k}", w.aisle, "bac", area(w.x - half, w.landing, w.x + half, top), "xuong"),
            f"duoi-{k}": Doan(f"duoi-{k}", f"mieng-{k}", w.aisle, "bac", area(w.x - half, 0, w.x + half, w.mouth + 0.1), "len"),
            f"thang-{k}": Doan(f"mieng-{k}", f"day-{k}", w.width, "bac",
                               area(w.x - w.width / 2, w.wall, w.x + w.width / 2, w.back - GOAL - CLEAR), "xuong")}
        for name, side in (("trai", -1), ("phai", 1)):
            mid = w.beside(side)
            lane = area(mid - w.side / 2, w.wall, mid + w.side / 2, w.landing)
            # Vòng tròn cuối lối phụ chạm cả hai bên: lúc đông bị đẩy sang bên kia vẫn được tính là đã qua
            points |= {f"{name}-tren-{k}": Diem((mid, high), 0.0), f"{name}-duoi-{k}": Diem((w.x, low), w.outer),
                       f"{name}-chan-{k}": Diem((mid, low), 0.8)}
            parts[f"{name}-{k}"] = Doan(f"{name}-tren-{k}", f"{name}-duoi-{k}", w.side, "bac", lane, "xuong")
            # Đoạn đi lên phải ôm cả hàng ghế ngang miệng, không thì người ở hàng đó tới nơi mà không được tính là đã vào lối
            climb = area(mid - w.side / 2, w.mouth - 0.3, mid + w.side / 2, w.landing)
            parts[f"{name}-len-{k}"] = Doan(f"{name}-chan-{k}", f"re-{k}", w.side, "bac", climb, "len")
        goals[str(k)] = Dich(f"day-{k}", ring(goal_of(w))["ngoai"])
    for a in range(1, len(wells) + 1):
        for b in range(1, len(wells) + 1):
            if a != b:
                parts[f"ngang-{a}-{b}"] = Doan(f"re-{a}", f"re-{b}", 0.8)
    return points, parts, goals


def route(wells, walkable: Polygon, x: float, y: float, door: str) -> tuple[tuple[float, float], list[str]]:
    """(điểm đi tới đầu tiên, các đoạn phải qua) từ một ghế tới một cầu thang."""
    k = int(door)
    w = wells[k - 1]
    side = 1 if x > w.x else -1
    name = "phai" if side > 0 else "trai"
    own = min(range(len(wells)), key=lambda i: abs(wells[i].x - x)) + 1
    if own != k:
        near = wells[own - 1]
        away = (x - near.x) * (w.x - near.x) < 0  # ngồi phía bên kia cầu thang của mình
        if away and near.level(y) in ("mieng", "canh"):
            # cầu thang của mình chắn ngang hàng: đi lên theo lối phụ, sang ngang ở hàng trên miệng rẽ
            back = "phai" if x > near.x else "trai"
            return (near.beside(1 if x > near.x else -1), y), [f"{back}-len-{own}", f"ngang-{own}-{k}", f"{name}-{k}", f"thang-{k}"]
    level = w.level(y)
    if level == "tren":
        return (w.x, y), [f"tren-{k}", f"{name}-{k}", f"thang-{k}"]
    if level == "canh":
        return (w.beside(side), y), [f"{name}-{k}", f"thang-{k}"]
    if level == "mieng":
        return (w.x, w.wall + 0.4), [f"thang-{k}"]
    return (w.x, y), [f"duoi-{k}", f"thang-{k}"]


def parts_at(wells, walkable: Polygon, x: float, y: float, door: str) -> list[str]:
    """Các đoạn còn phải qua của một người đang ở giữa đường, không chỉ người còn ngồi ghế."""
    if any(abs(x - w.x) <= w.width / 2 and w.wall < y <= w.back for w in wells):  # đã vào lòng cầu thang
        return [f"thang-{min(range(len(wells)), key=lambda i: abs(wells[i].x - x)) + 1}"]
    return route(wells, walkable, x, y, door)[1]

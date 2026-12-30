"""Người khu này sang lối ra của khu khác, khi các khu đã ghép thành một mặt bằng (join.py).

Hai đường sang: đi ngang theo hàng ghế liền nhau, hoặc xuống hành lang rồi đi dọc hành lang.
Chọn theo quãng đường và tốc độ trên bậc, chưa tính chỗ đông. Lối mình đang đi còn dùng được thì không đổi.
Xe lăn không bao giờ được dẫn sang lối bậc: lối phẳng của khoang bị đóng thì chờ nhân viên tại khoang.

Nhận: Place đã ghép, các đoạn hành lang nối khu, lối ra bị đóng, vùng bị chặn giữa chừng.
Trả: Place có đường đi dọc hành lang, Place đã đổi lối, và ai phải đi vòng khi có vùng bị chặn."""
import math
from dataclasses import replace

from shapely import LineString, Point, Polygon, unary_union

from .detour import Detour, News, turn_back
from ..movement.engine import overlaps
from .exposure import Air, nearby
from .fire import SEE
from ..layout.place import Diem, Doan, Place, PlaceError, check

DOOR = 6.0  # mét: lối ra cách tim hành lang gần hơn mức này thì coi là mở vào hành lang đó


def rows_of(place: Place) -> list[float]:
    """Tung độ các hàng ghế đang có người, là chỗ đi ngang được."""
    return sorted({p.cho[1] for p in place.nguoi})


def chair_goals(place: Place) -> set[str]:
    """Các đích dành riêng cho xe lăn."""
    return {p.dich for p in place.nguoi if p.than}


def for_walkers(place: Place) -> Place:
    """Cùng mặt bằng nhưng bỏ đích và đoạn chỉ dành cho xe lăn, để không dẫn người đi bộ vào đó."""
    chairs = chair_goals(place)
    ways = {d for p in place.nguoi if p.than for d in p.duong}
    return replace(place, dich={k: v for k, v in place.dich.items() if k not in chairs},
                   doan={k: v for k, v in place.doan.items() if k not in ways},
                   chan=[c for c in place.chan if c not in chairs | ways]) if chairs else place


def with_corridor(place: Place, links: list[tuple[float, float, float, float]]) -> Place:
    """Thêm đường đi dọc hành lang giữa các lối ra. links: đoạn sàn nối khu, (trái, dưới, phải, trên), như ở join.
    Chỉ nối hai lối ra khi đi thẳng dọc hành lang không vướng tường."""
    floor = place.area.buffer(0.01)
    chairs = chair_goals(place)
    points, parts, goals, tail = dict(place.diem), dict(place.doan), dict(place.dich), {}
    for low, high in sorted({(b[1], b[3]) for b in links}):
        middle, hall = (low + high) / 2, []
        for name, goal in place.dich.items():
            spot = Point(Polygon(goal.vung).centroid.x, middle)
            if name not in tail and name not in chairs and floor.covers(spot) and spot.distance(Polygon(goal.vung)) <= DOOR:
                hall.append((spot.x, name))
        for x, name in sorted(hall):
            # Phải xuống tới hành lang rồi mới rẽ. Không có điểm này thì lõi chọn đường ngắn nhất, có thể chui qua khe cạnh khoang xe lăn.
            points[f"{name}-sanh"] = Diem((x, middle), (high - low) / 2)
            ends = [s for s in place.doan.values() if s.den == place.dich[name].diem]
            parts[f"{name}-ra"] = Doan(place.dich[name].diem, f"{name}-sanh", max(s.rong for s in ends))
            goals[name] = replace(place.dich[name], diem=f"{name}-sanh")
            tail[name] = f"{name}-ra"
        for (x0, a), (x1, b) in zip(sorted(hall), sorted(hall)[1:]):
            if floor.covers(LineString([(x0, middle), (x1, middle)])):
                parts[f"doc-{a}-{b}"] = Doan(f"{a}-sanh", f"{b}-sanh", high - low)
                parts[f"doc-{b}-{a}"] = Doan(f"{b}-sanh", f"{a}-sanh", high - low)
    people = [replace(p, duong=[*p.duong, tail[p.dich]]) if p.dich in tail else p for p in place.nguoi]
    whole = replace(place, diem=points, doan=parts, dich=goals, nguoi=people)
    check(whole)
    return whole


def open_spares(place: Place, areas: set[str]) -> Place:
    """Mở các lối dự phòng của những khu này. Bình thường chúng đóng vì thiết kế không chia ai vào."""
    spare = {d for d in place.ve.get("du_phong", []) if d.split("-")[0] in areas}
    return replace(place, chan=[c for c in place.chan if c not in spare]) if spare else place


def close_doors(place: Place, shut: list[str], levels: list[float] | None = None) -> Place:
    """Đóng các lối ra này từ đầu: ai định ra lối đó thì sang lối gần nhất còn tới được, kể cả của khu khác.
    Hai người đi cùng thì đi cùng một lối. Xe lăn có lối phẳng đi ra đúng lối này thì ở lại khoang: không mô phỏng,
    số xe ghi ở ve["xe_lan_cho"]."""
    if unknown := set(shut) - set(place.dich):
        raise PlaceError(f"Không có lối ra: {', '.join(sorted(unknown))}")
    place = open_spares(place, {d.split("-")[0] for d in shut})
    gone = [Polygon(place.dich[d].vung) for d in shut]
    held = {d for d in chair_goals(place) if any(overlaps(Polygon(place.dich[d].vung), g) for g in gone)}
    stay = [i for i, p in enumerate(place.nguoi) if p.dich not in held]
    new = {i: k for k, i in enumerate(stay)}
    waiting = place.ve.get("xe_lan_cho", 0) + len(place.nguoi) - len(stay)
    place = replace(place, ve=place.ve | {"xe_lan_cho": waiting},
                    nguoi=[replace(p, di_cung=None if p.di_cung is None else new[p.di_cung]) for p in (place.nguoi[i] for i in stay)])
    closed = replace(place, chan=sorted({*place.chan, *shut, *held}))
    lost = {i for i, p in enumerate(place.nguoi) if p.dich in shut}
    detour = Detour(for_walkers(closed), unary_union(gone), levels or rows_of(place)) if lost else None
    people, stuck = list(place.nguoi), 0
    for i in sorted(lost):
        p = place.nguoi[i]
        ahead = people[p.di_cung] if p.di_cung in lost and p.di_cung < i else None
        if ahead:  # theo đúng đường của người đi cùng
            spot, way, goal = detour.join(ahead.duong[0], *p.cho)[1], ahead.duong, ahead.dich
        elif found := detour.find(*p.cho):
            spot, way, goal = found
        else:
            stuck += 1
            continue
        people[i] = replace(p, vao=spot, duong=list(way), dich=goal)
    if stuck:
        raise PlaceError(f"{stuck} người không còn lối ra nào tới được")
    moved = replace(closed, nguoi=people)
    check(moved)
    return moved


def on_floor(place: Place, area: Polygon, at: float) -> None:
    if not math.isfinite(at) or at < 0 or area.is_empty or not place.area.intersects(area):
        raise PlaceError("Vùng bị chặn phải nằm trên mặt bằng và bắt đầu từ giây 0 trở đi")


class Blocked:
    """Một vùng sàn không đi qua được nữa từ giây `at`. Lõi hỏi hàm này mỗi 2 giây: ai đổi sang đường nào, kể cả sang khu khác.
    Giống Escape của fire.py nhưng chỉ cần Place, nên dùng được cho mặt bằng đã ghép."""

    def __init__(self, place: Place, area: Polygon, at: float, see: float = SEE, levels: list[float] | None = None, air: Air | None = None):
        on_floor(place, area, at)
        self.area, self.at, self.see, self.air, self.news = area, at, see, air, News()
        self.chairs, self.detour = chair_goals(place), Detour(for_walkers(place), area, levels or rows_of(place))

    def __call__(self, people: dict[int, tuple], time: float) -> dict[int, tuple]:
        walking = {a: v for a, v in people.items() if v[1] not in self.chairs}
        return turn_back(self.detour, self.news, walking, lambda p: nearby(self.area, p, self.see, self.air, time))

    def report(self) -> dict:
        return {"kind": "fire", "at": self.at, "see": self.see, "area": [list(p) for p in self.area.exterior.coords],
                "lit": None, "leds": [], "power": None, "obeyed": 0, "asked": 0}

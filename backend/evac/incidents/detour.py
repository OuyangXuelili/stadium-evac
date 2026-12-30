"""Tìm đường khác khi một vùng sàn không đi qua được nữa, trên mạng điểm và đoạn của mặt bằng.

Không cần biết nơi đó là khán đài kiểu nào: chỉ dùng sàn, các đoạn và các đích còn mở của Place.

Nhận: Place, vùng bị chặn. Trả: đường đang đi có bị cắt không, và đường mới của một người."""
import heapq
import math

from shapely import LineString, Point, Polygon
from shapely.prepared import prep

from ..movement.engine import overlaps
from ..layout.place import Place

NEAR = 0.05  # mét, sai số khi hỏi một đường thẳng có nằm trọn trên sàn không
INSET = 0.3  # mét: điểm rẽ vào một lối phải nằm sâu trong lối chừng này, không thì tới nơi mà chưa được tính là đã vào
TELL = 2.0  # mét, giả định: người quay lại đi ngang trong khoảng này thì báo cho người đang đi tới biết lối đã bị chặn.
# Không có điều này thì hai dòng người đi ngược chiều kẹt cứng trong một hàng ghế: người chưa biết cứ đẩy tới
WALKED = 1.0  # mét, giả định: quay lại và đi được chừng này thì người khác mới nhìn ra là đang quay lại
SIDE = 0.8  # mét: đứng ngay trong lối đó hoặc lối đó là chỗ đến thì không tính là vượt qua
OWN = 5.0  # mét: vạch ra lệch lối bậc ít hơn mức này thì là lối ra của chính lối bậc đó
LINK = 2.0  # mét: hết đoạn này sang đầu đoạn kia gần hơn mức này và không vướng gì thì coi là nối nhau, ví dụ ở chỗ rẽ


class News:
    """Tin lối bị chặn truyền miệng: người đã quay lại và đi được một đoạn thì báo cho người họ gặp."""

    def __init__(self):
        self.turned = {}  # {người đã đổi đường: chỗ đứng lúc đổi}
        self.before = {}  # như trên, của các chặng trước khi có thêm chỗ bị chặn, xem several.py

    def hear(self, people: dict[int, tuple]) -> None:
        """people như lõi đưa vào. Gọi một lần mỗi lượt hỏi, trước khi dùng told()."""
        self.tellers = [people[a][0] for a, was in (self.before | self.turned).items() if a in people and math.dist(people[a][0], was) >= WALKED]

    def told(self, spot) -> bool:
        return any(math.dist(spot, other) <= TELL for other in self.tellers)


def turn_back(detour: "Detour", news: News, people: dict[int, tuple], knows) -> dict[int, tuple]:
    """{người: đường mới} cho ai đang đi về phía bị chặn và đã biết: tự thấy (knows) hoặc gặp người quay lại."""
    news.hear(people)
    out = {}
    for a, (spot, _, parts) in people.items():
        if (knows(spot) or news.told(spot)) and detour.cut(*spot, parts) and (way := detour.find(*spot)):
            news.turned[a], out[a] = spot, way
    return out


class Detour:
    def __init__(self, place: Place, area: Polygon, levels: list[float]):
        """levels: tung độ các hàng ghế, để người đang ở trên lối bậc biết hàng nào đi ngang được."""
        self.place, self.levels = place, levels
        self.area, self.floor = prep(area), prep(place.area.difference(area).buffer(NEAR))
        self.tracks = {n: self._track(s) for n, s in place.doan.items() if n not in place.chan}
        self.ends = {n: (way[0], way[-1]) for n, way in self.tracks.items()}
        slow = place.thong_so["he_so_tren_bac"]
        self.slow = {n: slow if place.doan[n].loai == "bac" else 1.0 for n in self.tracks}
        self.after = self._routes(area)

    def _track(self, part) -> list[tuple[float, float]]:
        """Đường đi trong một đoạn: điểm đầu, tim lối (nếu đoạn có đường bao), điểm cuối."""
        start, end = self.place.diem[part.tu].toa_do, self.place.diem[part.den].toa_do
        if not part.vung:
            return [start, end]
        box = list(Polygon(part.vung).minimum_rotated_rectangle.exterior.coords)[:4]
        middle = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(box, box[1:] + box[:1])]
        ahead = end[0] - start[0], end[1] - start[1]
        turn = lambda a, b: ((b[0] - a[0]) * ahead[0] + (b[1] - a[1]) * ahead[1]) / math.dist(a, b)  # noqa: E731
        first, last = max(((middle[i], middle[k]) for i, k in ((0, 2), (2, 0), (1, 3), (3, 1))), key=lambda two: turn(*two))
        cut = min(INSET, math.dist(first, last) / 2) / math.dist(first, last)
        slide = lambda a, b: (a[0] + (b[0] - a[0]) * cut, a[1] + (b[1] - a[1]) * cut)  # noqa: E731
        return [start, slide(first, last), slide(last, first), end]

    def _routes(self, area: Polygon) -> dict[str, tuple[float, list[str], str]]:
        """{đoạn: (giây từ cuối đoạn tới đích, các đoạn còn lại, đích)} theo đường nhanh nhất không qua vùng bị chặn."""
        place = self.place
        clear = {n for n, way in self.tracks.items() if not self.area.intersects(LineString(way))}
        open_goals = {g.diem: name for name, g in place.dich.items() if name not in place.chan and not overlaps(Polygon(g.vung), area)}
        queue = [(0.0, n, [], open_goals[place.doan[n].den]) for n in sorted(self.ends) if place.doan[n].den in open_goals]
        found = {}
        while queue:
            cost, name, rest, goal = heapq.heappop(queue)
            if name in found:
                continue
            found[name] = cost, rest, goal
            if name not in clear:  # vào giữa đoạn này thì được, đi trọn đoạn thì không
                continue
            start = self.ends[name][0]
            whole = cost + LineString(self.tracks[name]).length / self.slow[name]
            for before, (_, last) in self.ends.items():
                gap = math.dist(last, start)
                if before not in found and gap <= LINK and (gap == 0 or self.floor.covers(LineString([last, start]))):
                    heapq.heappush(queue, (whole + gap, before, [name, *rest], goal))
        return found

    def join(self, name: str, x: float, y: float) -> tuple[tuple[float, float], tuple[float, float]]:
        """(chỗ gặp đường tim kéo dài, chỗ gần nhất nằm trong lối) khi đi ngang từ (x, y) vào đoạn này."""
        track = self.tracks[name]
        (x0, y0), (x1, y1) = track[1:3] if len(track) > 2 else track
        long = (x1 - x0) ** 2 + (y1 - y0) ** 2
        t = ((x - x0) * (x1 - x0) + (y - y0) * (y1 - y0)) / long if long else 0.0  # đoạn quá ngắn thì hai đầu trùng nhau ở giữa
        at = lambda v: (x0 + v * (x1 - x0), y0 + v * (y1 - y0))  # noqa: E731
        return at(t), at(min(1.0, max(0.0, t)))

    def cut(self, x: float, y: float, parts) -> bool:
        """Đường còn lại của người này có đi qua vùng bị chặn không."""
        if not parts:
            return False
        _, spot = self.join(parts[0], x, y)
        line = [(x, y), spot, *self.tracks[parts[0]][-2:], *(p for part in parts[1:] for p in self.tracks[part])]
        return self.area.intersects(LineString(line))

    def find(self, x: float, y: float) -> tuple[tuple[float, float], tuple[str, ...], str] | None:
        """(điểm đi tới đầu tiên, các đoạn, đích) nhanh nhất mà không qua vùng bị chặn. Không có thì None."""
        best = self.search(x, y)
        return best and best[1]

    def search(self, x: float, y: float) -> tuple[float, tuple] | None:
        """Như _search, nhưng không dẫn ai đi vượt qua một lối đang mở để tới lối xa hơn."""
        skip = set()
        while (best := self._search(x, y, skip)) and self._passes(x, best[1]):
            skip.add(best[1][1][0])
        return best or self._search(x, y, set())

    def _passes(self, x: float, way: tuple) -> bool:
        """Giữa chỗ đứng và lối được chọn có một lối bậc khác còn đi ra được không."""
        (to, level), (first, *_), goal = way
        low, high = sorted((x, to))
        for name, (_, _, other) in self.after.items():
            if other == goal or name == first or not self.place.doan[name].vung:
                continue
            turn, spot = self.join(name, x, level)
            if low + SIDE < spot[0] < high - SIDE and turn == spot and abs(self._door(other) - spot[0]) <= OWN and not self.area.intersects(
                    LineString([spot, *self.tracks[name][-2:]])):
                return True
        return False

    def _door(self, goal: str) -> float:
        return Polygon(self.place.dich[goal].vung).centroid.x

    def _search(self, x: float, y: float, skip: set[str]) -> tuple[float, tuple] | None:
        """(quãng đường quy ra mét đường phẳng, đường như find trả về). Không có thì None.
        Đoạn đầu phải có đường bao, không thì lõi không biết lúc nào người đã vào đoạn."""
        best = None
        for name, (later, way, goal) in self.after.items():
            if name in skip or not self.place.doan[name].vung:
                continue
            for level in sorted({y, *self.levels}, key=lambda v: abs(v - y)):
                turn, spot = self.join(name, x, level)
                rest = [spot, *self.tracks[name][-2:]]
                walk = LineString([(x, y), (x, level), turn, spot])
                cost = walk.length + LineString(rest).length / self.slow[name] + later
                if best and cost >= best[0]:
                    continue
                if (self.floor.covers(walk) if walk.length else self.floor.covers(Point(x, y))) and not self.area.intersects(LineString(rest)):
                    best = cost, (spot, (name, *way), goal)
                    break
        return best

"""Khói, khí độc và nhiệt quanh vùng cháy ảnh hưởng tới người đang thoát thế nào.

Mọi số về đám cháy do người dùng nhập, theo từng mốc thời gian, lấy từ phần mềm cháy (FDS) hoặc từ kỹ sư phòng cháy.
Không nhập thì không tính. Ở đây chỉ có công thức có nguồn:
- Khói làm đi chậm lại: FDS+Evac (VTT Working Papers 119, 2009), trang 23, công thức 10.
- Khí độc tích lũy, tới 1 thì không tự đi được nữa: cùng tài liệu, trang 23, công thức 11 đến 14; trang 24 về ngưỡng 1.
- Bức xạ tới người: nguồn điểm, NISTIR 6546, công thức 7, lấy người quay mặt vào lửa.
- Ngưỡng 2,5 kW/m² và tầm nhìn 10 m: Engineers Australia, Tenability Criteria 2014, trang 13, 15; đổi độ dày khói sang tầm nhìn theo hình 5 trang 11.

Giả định: khói đều nhau trong khoảng `reach` mét quanh vùng cháy, ngoài khoảng đó không có khói. Không tính gió, mái, khói bay lên cao,
độ dốc khán đài. Nhiệt chỉ làm người ta quay lại sớm hơn và được đếm lại, không tính bỏng.
Kết quả không dùng để nói khán đài an toàn hay không.

Nhiều đám cháy cùng có số: người ở chỗ khói chồng nhau thì cộng hệ số tắt và cộng liều, bức xạ của các đám cũng cộng lại.

Nhận: Walkers, [(vùng cháy, Air)]. Trả: ai đi chậm lại, ai không tự đi được nữa, và số liệu để báo cáo."""
import math
from dataclasses import dataclass

import numpy as np
import shapely
from shapely import Polygon

from ..movement.walkers import Walkers

ALPHA, BETA, SLOWEST = 0.706, -0.057, 0.1  # W119 trang 23: m/s, m²/s, và phần tốc độ thấp nhất còn lại
NORMAL_O2 = 20.9  # % thể tích, W119 công thức 13
DOWN = 1.0  # liều tích lũy, W119 trang 24
PAIN = 2.5  # kW/m²
DIM = 10.0  # mét tầm nhìn
EVERY = 1.0  # giây giữa hai lần tính


@dataclass(frozen=True)
class Level:
    """Tình trạng đám cháy từ giây `at` tới mốc kế tiếp. Để trống là chưa có số, không tính phần đó."""
    at: float  # giây sau hiệu lệnh
    power: float | None = None  # kW, công suất cháy
    reach: float | None = None  # mét, khói lan tới đâu tính từ mép vùng cháy
    smoke: float | None = None  # 1/m, hệ số tắt của khói
    co: float | None = None  # ppm
    co2: float | None = None  # % thể tích
    o2: float | None = None  # % thể tích


@dataclass(frozen=True)
class Air:
    levels: tuple[Level, ...]  # theo thứ tự thời gian
    radiative: float | None = None  # phần công suất thành bức xạ, từ 0 đến 1

    def now(self, time: float) -> Level | None:
        return next((v for v in reversed(self.levels) if v.at <= time), None)

    def pain_reach(self, time: float) -> float:
        """Cách tâm vùng cháy trong chừng này mét thì bức xạ vượt PAIN."""
        level = self.now(time)
        return math.sqrt((self.radiative or 0) * (level.power or 0) / (4 * math.pi * PAIN)) if level else 0.0


def slowdown(smoke: float) -> float:
    """Còn đi được bằng mấy phần tốc độ bình thường."""
    return max(SLOWEST, 1 + BETA / ALPHA * smoke)


def sight(smoke: float) -> float:
    """Tầm nhìn, mét. Hình 5: 10 m ứng với mật độ quang 0,1 mỗi mét; hệ số tắt = mật độ quang nhân ln 10."""
    return math.log(10) / smoke if smoke else math.inf


def dose_rate(level: Level) -> float:
    """Liều khí độc nhận thêm mỗi giây."""
    total = 0.0
    if level.co:
        total = 4.607e-7 * level.co ** 1.036 * math.exp(0.1930 * (level.co2 or 0) + 2.0004) / 7.1
    if level.o2 is not None and level.o2 < NORMAL_O2:
        total += 1 / (60 * math.exp(8.13 - 0.54 * (NORMAL_O2 - level.o2)))
    return total


def radiation(power: float, radiative: float, distance):
    """kW/m² ở cách tâm vùng cháy chừng này mét."""
    return radiative * power / (4 * math.pi * np.maximum(distance, 0.1) ** 2)


def nearby(area: Polygon, point, see: float, air: Air | None, time: float) -> bool:
    """Người ở đây đã biết lối phía trước bị cháy chặn chưa: tới gần `see` mét, hoặc đã thấy rát vì nhiệt."""
    spot = shapely.Point(point)
    return area.distance(spot) <= see or bool(air) and area.centroid.distance(spot) <= air.pain_reach(time)


class Exposure:
    def __init__(self, walkers: Walkers, sources: list[tuple[Polygon, Air]]):
        self.w, self.sources = walkers, sources
        self.next = min((air.levels[0].at for _, air in sources), default=math.inf)
        self.dose, self.down = {}, set()
        self.in_smoke, self.dim, self.hot, self.peak = set(), set(), set(), 0.0

    def update(self) -> set[int]:
        """Trả về ai đổi tốc độ. Ai không tự đi được nữa thì đưa ra khỏi mặt sàn, không chắn người khác, như FDS+Evac."""
        w = self.w
        if w.crowd.time < self.next:
            return set()
        self.next += EVERY
        places = w.crowd.places()
        ids, spots = np.array(list(places)), shapely.points(np.array(list(places.values())).reshape(-1, 2))
        heat, rate, smoke = np.zeros(len(ids)), {}, {}
        for area, air in self.sources:
            level = air.now(w.crowd.time)
            if level is None:  # đám này chưa có số ở giây này
                continue
            inside = ids[shapely.distance(spots, area) <= level.reach] if level.reach is not None and len(ids) else []
            if level.power and air.radiative and len(ids):
                heat += radiation(level.power, air.radiative, shapely.distance(spots, area.centroid))
            more = dose_rate(level) * EVERY
            for a in {int(a) for a in inside}:
                if more:
                    rate[a] = rate.get(a, 0.0) + more
                if level.smoke:
                    smoke[a] = smoke.get(a, 0.0) + level.smoke
        self.hot |= {int(a) for a in ids[heat >= PAIN]}
        self.peak = max(self.peak, float(heat.max(initial=0.0)))
        for a, more in rate.items():
            self.dose[a] = self.dose.get(a, 0.0) + more
        fallen = {a for a in rate if self.dose[a] >= DOWN}
        if fallen:
            self.down |= fallen
            w.crowd.remove(fallen)
            w.forget(fallen)
        slow = {a: slowdown(k) for a, k in smoke.items() if a not in fallen}
        self.in_smoke |= smoke.keys()
        self.dim |= {a for a, k in smoke.items() if sight(k) < DIM}
        changed = {a for a in slow.keys() | w.hazy.keys() if slow.get(a) != w.hazy.get(a)} & places.keys() - fallen
        w.hazy = slow
        return changed

    def report(self) -> dict:
        return {"in_smoke": len(self.w.people(self.in_smoke)), "dim": len(self.w.people(self.dim)), "hot": len(self.w.people(self.hot)), "down": len(self.w.people(self.down)),
                "max_dose": round(max(self.dose.values(), default=0.0), 3), "max_heat": round(self.peak, 2)}

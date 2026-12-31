"""Lõi mô phỏng chung: đọc một nơi ở định dạng chung (place.py), cho mọi người đi ra, ghi quỹ đạo.

Không có chỗ nào ở đây hỏi nơi đó là khán đài hay khu đô thị. Mỗi quy tắc đi đứng ở một file riêng:
walkers.py (ai đang ở đâu trên đường của mình), companions.py (hai người chờ nhau), squeezing.py (lách chỗ kẹt),
passing.py (nhường người đi ngược chiều trong hàng ghế), blocking.py (mất một vùng sàn giữa chừng),
exposure.py (khói, khí độc, nhiệt). JuPedSim chỉ được gọi trong engine.py.

Nhận: một Place, một seed. Trả: file quỹ đạo và ghi chú của lượt."""
import json
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import numpy as np
from shapely import Polygon

from .blocking import Blocking
from .choosing import Choosing
from .companions import Companions
from .engine import Crowd
from ..incidents.exposure import Exposure
from .passing import Passing
from ..layout.place import Place, check
from .squeezing import JAM_TIME, Squeezing
from .walkers import Walkers, draw

# Chỉnh theo thí nghiệm 300 người ở ESPRIT arena (validate.py). Lưu lượng qua lối hẹp cao
# hơn mức thiết kế tối đa của Green Guide, vì thí nghiệm thật cũng cao hơn mức đó.
RADIUS = 0.15
# Mặc định của JuPedSim là 5: góc tường đẩy người ngược lại, hàng ghế bị kẹt cứng.
WALL_PUSH = 1.0
TIME_GAP = 0.8
DT = 0.05
FRAME_TIME = 0.2  # giây giữa hai khung hình được ghi; đông người thì ghi thưa gấp đôi
CROWD = 600
CONTROL_TIME = 0.25  # giây giữa hai lần cập nhật tốc độ, lối đi
REROUTE_EVERY = 2.0  # giây giữa hai lần xem xét đổi cửa
# JuPedSim dò người trong 3 m và tường trong 4 m, ghi cứng trong mã nguồn, tốn gần hết thời gian.
# Mô hình chỉ cần nhìn xa bằng tốc độ * TIME_GAP + thân người (tối đa 1,9 m). Phóng to mọi độ dài
# cùng một tỷ lệ thì công thức đi bộ không đổi, còn tầm dò rút lại: 3 / 1,5 = 2 m.
SIGHT = 3.0
SCALE = 1.5


@dataclass(frozen=True)
class Result:
    evacuated: int
    remaining: int
    total_time: float
    switched: int  # số người đã đổi cửa ít nhất một lần
    mean_reaction: float  # giay


class Floor:
    """Ai đang ở đoạn nào: để biết lúc nào một người đã vào lối, và đi trên bậc thì chậm bao nhiêu."""

    def __init__(self, walkers: Walkers, every_part: bool):
        """every_part: theo dõi mọi đoạn, cần khi có thể đổi đường giữa chừng. Không thì chỉ các đoạn đầu."""
        self.w, place = walkers, walkers.place
        self.stairs = {n: s.huong for n, s in place.doan.items() if s.loai == "bac"}
        self.first = {n for n, s in place.doan.items() if s.vung} if every_part else {p.duong[0] for p in place.nguoi}
        self.zones = {n: walkers.crowd.zone(Polygon(s.vung)) for n, s in place.doan.items() if s.vung and (n in self.first or n in self.stairs)}
        self.on_steps = cache(self._on_steps)

    def _on_steps(self, group: str | None, way: str) -> float:
        """Tốc độ trên bậc so với đường phẳng: theo nhóm và chiều đi nếu có số đo, không thì theo hệ số chung."""
        params = self.w.place.thong_so
        g = params["nhom"].get(group) or {}
        return g["toc_do_bac"][way] / g["toc_do"][0] if way and "toc_do_bac" in g else params["he_so_tren_bac"]

    def update(self) -> set[int]:
        """Cho người vừa vào lối đi tiếp và trả về những người cần đổi tốc độ.

        Khi hai chiều dùng chung bậc, lấy chiều theo đoạn đang đi. Sửa lỗi lấy chiều
        của vùng duyệt cuối có thể làm đổi tốc độ, quỹ đạo và thời gian sơ tán.
        """
        w = self.w
        inside = {n: w.crowd.inside(z) for n, z in self.zones.items()}
        for n in self.first:
            for a in inside[n] & w.entering:
                if w.path[a][0] == n:  # đi ngang qua lối khác thì chưa rẽ
                    w.entering.remove(a)
                    w.crowd.send(a, w.onward(w.path[a], w.target[a]))
        now = {}
        for n, way in self.stairs.items():
            for a in inside[n]:
                direction = way
                if a in now:
                    # togo chỉ cập nhật step khi cần so khoảng cách, nên có thể vẫn đang ghi đoạn trước.
                    route = w.path[a][w.step[a]:]
                    direction = next((self.stairs[s] for s in route if s in self.stairs and a in inside[s]),
                                     self.stairs.get(route[0], ""))
                now[a] = min(self.on_steps(w.kind[b], direction) for b in w.people([a]))
        changed = {a for a in now.keys() | w.slow.keys() if now.get(a) != w.slow.get(a)}
        w.slow = now
        return changed


def run(place: Place, out: Path, rng: np.random.Generator, limit: float = 900, radius: float = RADIUS,
        time_gap: float = TIME_GAP, react: bool = True, stall: float = 90,
        wall: float = WALL_PUSH, dt: float = DT, scale: float = SCALE,
        jam: float = JAM_TIME,
        change_goal: Callable[[dict, np.random.Generator], dict[int, str]] | None = None,
        on_progress: Callable[[float, int], None] | None = None, incident=None, choose: bool = False) -> Result:
    """incident: vùng sàn mất đi giữa chừng và ai phải đi vòng, xem blocking.py.
    choose: mỗi người tự chọn lối trong hàng ghế của mình theo thời gian ước tính, xem choosing.py.
    change_goal: hàm nhận {người: (chỗ đứng, đích)} và trả về ai nên đổi sang đích nào; bỏ trống thì không ai đổi.
    jam: đứng yên đầu hàng chừng này giây thì được lách.
    stall: sau khi mọi người đã đứng dậy, chừng này giây không ai ra thêm thì coi là kẹt và dừng.
    scale: 1 = không phóng to, chỉ dùng để đối chiếu."""
    check(place)
    who, high = place.nguoi, place.thong_so["toc_do_trong_khoang"][1]
    out.unlink(missing_ok=True)
    frame_time = FRAME_TIME * (2 if len(who) > CROWD else 1)
    k = min(scale, SIGHT / (high * time_gap + 2 * radius)) if scale > 1 else 1
    # giữ dải lưng ghế: bỏ đi thì nhanh hơn nhưng người tràn sang hàng khác
    crowd = Crowd(place.area, dt, k, out, every=round(frame_time / dt))
    w = Walkers(place, crowd, radius)
    for goal in (g for g in place.dich if g not in place.chan):
        for route in sorted({tuple(p.duong) for p in who if change_goal or p.dich == goal}):
            w.onward(route, goal)
    speeds, starts, pairs = draw(place, rng, react)
    for person, speed, start in zip(who, speeds, starts):
        w.add(person, speed, start, time_gap, wall)
    notes = {"reaction": dict(w.seated), "speed": dict(w.base), "group": {a: g for a, g in w.kind.items() if g is not None},
             "pairs": [(w.ids[i], w.ids[j]) for i, j in pairs]}

    floor, companions = Floor(w, bool(incident) or choose), Companions(w, notes["pairs"])
    squeezing, passing, blocking = Squeezing(w, jam), Passing(w), Blocking(w, incident)
    choosing = Choosing(w) if choose else None
    air = getattr(incident, "air", None)
    exposure = Exposure(w, getattr(incident, "sources", None) or ([(incident.area, air)] if air else []))
    total, switched, next_change = len(who), blocking.switched, REROUTE_EVERY
    left, last_progress = crowd.count, 0.0
    while crowd.count > len(w.people(blocking.cut_off)) and crowd.time < limit:
        if blocking.update(companions.pairs) or crowd.count < left or w.seated:
            left, last_progress = crowd.count, crowd.time
        elif crowd.time - last_progress > stall:  # đã kẹt, chạy tiếp cũng vô ích
            break
        for a in [a for a, t in w.seated.items() if t <= crowd.time]:  # tới giờ đứng dậy
            del w.seated[a]
            w.pace(a)
        hazy = exposure.update()
        blocking.cut_off -= exposure.down
        for a in hazy | floor.update() | companions.update(squeezing.slim):
            if a not in w.seated:
                w.pace(a)
        squeezing.update(companions.aside, blocking.cut_off)
        passing.update(squeezing.slim)
        if choosing:
            choosing.update(blocking.area, blocking.switched)
        if change_goal and crowd.time >= next_change:
            next_change += REROUTE_EVERY
            for a, goal in change_goal({a: (p, w.target[a]) for a, p in crowd.places().items()}, rng).items():
                crowd.send(a, w.onward(w.path[a], goal))
                w.target[a] = goal
                switched.add(a)
        if on_progress:
            on_progress(crowd.time, crowd.count)
        if companions.pairs:
            companions.join(squeezing.slim | passing.tucked.keys() | w.capped.keys() | blocking.cut_off)
        crowd.step(round(CONTROL_TIME / dt))
    crowd.close()
    hit, down, switched = set(w.people(blocking.hit)), set(w.people(exposure.down)), set(w.people(switched))
    if choosing:
        notes["chose"] = sorted(w.people(choosing.switched))
        switched = switched | set(w.people(choosing.switched))
    notes["stuck"] = [*w.people(crowd.places()), *hit, *down]
    if incident:
        notes["hit"] = sorted(hit)  # đã nằm trong stuck, ghi riêng để không lẫn với chỗ ùn
        notes["incident"] = incident.report() | {"hit": len(hit), "cut_off": len(w.people(blocking.cut_off)), "rerouted": len(w.people(blocking.switched))}
        for stage, n in zip(notes["incident"].get("stages", []), blocking.hits):
            stage["hit"] = n
        if exposure.sources:
            notes["incident"]["exposure"] = exposure.report()
            notes["down"] = sorted(down)
    notes["slips"] = crowd.slips  # bị ép qua mép tường và được giữ lại, xem engine.py
    notes["freed"] = squeezing.freed  # chèn nhau ở miệng hàng ghế, phải nhường từng người, xem squeezing.py
    notes["goal"] = w.target | {b: w.target[a] for a, b in w.mate.items()}
    notes["joined"] = sorted(w.mate.items())  # các cặp đã đi thành một khối, xem companions.py
    notes["switched"] = sorted(switched)
    notes["zone"] = {a: p.khu for a, p in zip(w.ids, who)}
    out.with_suffix(".json").write_text(json.dumps(notes))
    return Result(total - crowd.count - len(hit) - len(down), crowd.count + len(hit) + len(down), crowd.time, len(switched), float(starts.mean()))

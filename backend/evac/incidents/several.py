"""Nhiều vùng cháy, nhiều chỗ vật rơi trong cùng một lượt, mỗi chỗ có giờ bắt đầu riêng.

Mỗi lần có thêm chỗ bị chặn là một chặng. Từ chặng đó, đường đi vòng tránh mọi chỗ đã bị chặn, và ai đã đổi đường
mà đường mới lại bị chặn tiếp thì được đổi lần nữa. Cách biết lối bị chặn vẫn như một chỗ: tới gần, thấy rát vì nhiệt,
gặp người quay lại, hoặc theo đèn LED nếu lượt có đèn (signs.py). Giả định: mỗi chặng đèn tính lại hướng sau DELAY giây,
người đã theo đèn ở chặng trước thì chặng sau vẫn theo.
Một chỗ thì không dùng tới file này: fire.py, incident.py, signs.py, crossing.py giữ nguyên cách chạy cũ.

Nhận: Place, các chỗ bị chặn kèm giờ. Trả: ai đổi đường, và từng chỗ, từng chặng để vẽ và báo cáo."""
from dataclasses import asdict, dataclass, field

from shapely import Polygon, unary_union

from .crossing import chair_goals, for_walkers, on_floor
from .exposure import Air, nearby
from .fire import SEE, Fire, aisles_hit, fire_area
from .incident import DELAY, FOLLOW, SEE as SEE_FALLEN, Incident, fallen_area
from ..layout.place import Place
from .signs import Signs


@dataclass(frozen=True)
class Part:
    """Một vùng sàn mất đi giữa chừng, tọa độ trên mặt bằng đang chạy."""
    area: Polygon
    at: float  # giây sau hiệu lệnh
    kind: str = "fire"  # fire hoặc fallen
    led: bool = False  # chỉ với vật rơi
    see: float = SEE  # mét, chỉ với vùng cháy; vật rơi dùng mức của incident.py
    air: Air | None = None  # khói và nhiệt, chỉ với vùng cháy
    facts: dict = field(default_factory=dict)  # mô tả để kèm vào kết quả


def part_of(stand, hazard: Fire | Incident) -> Part:
    if isinstance(hazard, Fire):
        facts = {"kind": "fire", **{k: v for k, v in asdict(hazard).items() if k != "air"}, "aisles": aisles_hit(stand, hazard)}
        return Part(fire_area(stand, hazard), hazard.at, "fire", False, hazard.see, hazard.air, facts)
    return Part(fallen_area(stand, hazard), hazard.at, "fallen", hazard.led, facts=hazard.to_dict())


class Several:
    """Lõi hỏi hàm này mỗi 2 giây kể từ chỗ bị chặn đầu tiên."""

    def __init__(self, place: Place, parts: list[Part], levels: list[float], rng, delay: float = DELAY, follow: float = FOLLOW):
        for p in parts:
            on_floor(place, p.area, p.at)
        self.parts, self.levels, self.rng, self.delay, self.follow = parts, levels, rng, delay, follow
        self.place, self.skip, self.led = for_walkers(place), chair_goals(place), any(p.led for p in parts)
        # blocking.py đọc: từ giây nào thì mọi chỗ đã bị chặn gồm những đâu
        ordered = sorted(parts, key=lambda p: (p.at, p.area.wkb))  # đặt chỗ nào trước cũng ra cùng một kết quả
        self.stages = [(t, unary_union([p.area for p in ordered if p.at <= t])) for t in sorted({p.at for p in parts})]
        self.at = self.stages[0][0]
        self.sources = [(p.area, p.air) for p in ordered if p.air]  # exposure.py đọc
        self.now, self.obey, self.told, self.done = None, {}, {}, []

    def _stage(self, time: float) -> Signs:
        """Chặng đang diễn ra. Sang chặng mới thì tính lại mạng đường, giữ ai theo đèn và ai đang quay lại."""
        while len(self.done) < len(self.stages) and time >= self.stages[len(self.done)][0]:
            at, area = self.stages[len(self.done)]
            begun = [p for p in self.parts if p.at <= at]
            if self.now:
                self.told |= self.now.news.turned
            self.now = Signs(self.place, area, at, self.levels, self.rng, self.led, self.delay, self.follow, skip=self.skip,
                             knows=lambda spot, t, begun=begun: any(nearby(p.area, spot, SEE_FALLEN if p.kind == "fallen" else p.see, p.air, t) for p in begun))
            self.now.obey, self.now.news.before = self.obey, self.told
            self.done.append(self.now)
        return self.now

    def __call__(self, people: dict[int, tuple], time: float) -> dict[int, tuple]:
        return self._stage(time)(people, time)

    def report(self) -> dict:
        """items: từng chỗ bị chặn. stages: từng chặng đã diễn ra, kèm hướng đèn của chặng đó."""
        stages = [{"at": s.at, "lit": s.lit, "leds": s.lamps() if self.led else []} for s in self.done]
        return {"kind": "several", "at": self.at, "led": self.led, "items": [{**p.facts, "at": p.at, "area": [list(c) for c in p.area.exterior.coords]} for p in self.parts],
                "stages": stages, "area": [], "leds": [], "lit": next((s["lit"] for s in stages if s["lit"] is not None), None), "power": None,
                "obeyed": sum(self.obey.values()), "asked": len(self.obey)}

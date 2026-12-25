"""Chạy chung cả tầng đã ghép (join.py), người khu này sang được lối ra của khu khác (crossing.py):

python -m evac.tier <mặt bằng đã ghép .json> <file ra .sqlite> [--seed 1] [--share 1] [--shut A-3 ...]
                    [--fire trái dưới phải trên] [--fallen trái dưới phải trên [--led]] [--at 30]

--share: lấy ngẫu nhiên chừng này phần khán giả, cặp đi cùng được giữ nguyên. Vùng cháy và chỗ vật rơi tính bằng mét trên mặt bằng chung.
--led: đèn LED đổi hướng sau khi vật rơi, xem signs.py. Trên web thì chạy qua services/tier.py.

Nhận: Place đã ghép, lối bị đóng, vùng cháy hoặc vật rơi, seed. Trả: file quỹ đạo và kết quả từng khu."""
import argparse
import json
import sqlite3
import sys
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
from shapely import Polygon, box

from .core import run as run_place
from .crossing import Blocked, chair_goals, close_doors, for_walkers, on_floor, with_corridor
from .exposure import Air
from .fire import SEE
from .place import Place, from_dict
from .signs import Signs


@dataclass(frozen=True)
class Closure:
    """Vùng sàn mất đi giữa chừng, tọa độ trên mặt bằng chung."""
    area: Polygon
    at: float  # giây sau hiệu lệnh
    kind: str = "fire"  # fire hoặc fallen
    led: bool = False  # chỉ với vật rơi
    see: float = SEE  # mét, chỉ với vùng cháy; vật rơi dùng mức của incident.py
    air: Air | None = None  # khói và nhiệt, chỉ với vùng cháy
    facts: dict = field(default_factory=dict)  # mô tả để kèm vào kết quả

    def guide(self, place: Place, rng: np.random.Generator):
        on_floor(place, self.area, self.at)
        rows = place.ve.get("hang")
        if self.kind == "fallen":
            return Signs(for_walkers(place), self.area, self.at, rows, rng, self.led, facts={"at": self.at, "led": self.led, **self.facts}, skip=chair_goals(place))
        return Blocked(place, self.area, self.at, self.see, rows, self.air)


def thin(place: Place, share: float, rng: np.random.Generator) -> Place:
    """Lấy một phần khán giả. Hai người đi cùng thì cùng được lấy hoặc cùng bỏ, xe lăn giữ đủ."""
    keep = set()
    for i, p in enumerate(place.nguoi):
        if p.than or (p.di_cung is None or i < p.di_cung) and rng.random() < share:
            keep |= {i} if p.di_cung is None else {i, p.di_cung}
    order = {i: k for k, i in enumerate(sorted(keep))}
    return replace(place, nguoi=[replace(p, di_cung=order.get(p.di_cung)) for p in (place.nguoi[i] for i in order)])


def summary(place: Place, before: Place, db: Path) -> dict:
    """Kết quả từng khu, tính theo khu người đó ngồi. before: cùng danh sách người, trước khi có ai đổi lối."""
    notes = json.loads(db.with_suffix(".json").read_text())
    with closing(sqlite3.connect(db)) as s:
        fps = float(s.execute("SELECT value FROM metadata WHERE key = 'fps'").fetchone()[0])
        last = {a: f / fps for a, f in s.execute("SELECT id, MAX(frame) FROM trajectory_data GROUP BY id")}
    code = lambda name: name.split("-")[0]  # noqa: E731
    goals, inside, limits = notes["goal"], set(notes["stuck"]), place.ve.get("moc_tung_khu", {})

    def empty_area(name):
        return {"people": 0, "remaining": 0, "to_other": 0, "last_out": 0.0, "limit": limits.get(name)}

    areas = {name: empty_area(name) for name in limits}
    for a, p in zip(notes["zone"], before.nguoi):  # lõi ghi người theo đúng thứ tự trong danh sách
        name = code(p.khu)
        if name not in areas:
            areas[name] = empty_area(name)
        area = areas[name]
        area["people"] += 1
        if int(a) in inside:
            area["remaining"] += 1
        else:
            area["last_out"] = max(area["last_out"], round(last[int(a)], 1))
            area["to_other"] += code(goals[a]) != code(p.dich)
    return {"areas": areas, "chairs_waiting": place.ve.get("xe_lan_cho", 0),
            "exits": {d: sum(g == d and int(a) not in inside for a, g in goals.items()) for d in place.dich}}


def prepare(place: Place, rng: np.random.Generator, share: float = 1.0, shut: list[str] = ()) -> tuple[Place, Place]:
    """(trước khi có ai đổi lối, sau khi đóng các lối shut). Báo lỗi ở đây thì chưa tốn giờ mô phỏng nào."""
    base = with_corridor(thin(place, share, rng) if share < 1 else place, [tuple(b) for b in place.ve.get("noi", [])])
    return base, close_doors(base, list(shut), place.ve.get("hang")) if shut else base


def run_tier(place: Place, out: Path, seed: int = 1, share: float = 1.0, shut: list[str] = (), closure: Closure | None = None,
             limit: float = 900, on_progress: Callable[[float, int], None] | None = None) -> dict:
    rng = np.random.default_rng(seed)
    base, used = prepare(place, rng, share, shut)
    guide = closure and closure.guide(used, np.random.default_rng(seed + 10_000))
    result = run_place(used, out, rng, limit=limit, incident=guide, on_progress=on_progress)
    notes = json.loads(out.with_suffix(".json").read_text())
    if len(used.nguoi) < len(base.nguoi):  # xe lăn chờ tại khoang không có trong lượt chạy
        base = replace(base, nguoi=[p for p in base.nguoi if p.dich not in used.chan or not p.than])
    return {"seed": seed, "people": len(used.nguoi), "remaining": result.remaining, "total_time": round(result.total_time, 1), "switched": result.switched,
            **summary(used, base, out), "incident": notes.get("incident")}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("place", type=Path)
    ask.add_argument("out", type=Path)
    ask.add_argument("--seed", type=int, default=1)
    ask.add_argument("--share", type=float, default=1.0)
    ask.add_argument("--shut", nargs="*", default=[])
    ask.add_argument("--fire", nargs=4, type=float)
    ask.add_argument("--fallen", nargs=4, type=float)
    ask.add_argument("--led", action="store_true")
    ask.add_argument("--at", type=float, default=30.0)
    a = ask.parse_args()
    danger = Closure(box(*(a.fire or a.fallen)), a.at, "fire" if a.fire else "fallen", a.led) if a.fire or a.fallen else None
    whole = from_dict(json.loads(a.place.read_text(encoding="utf-8")))
    print(json.dumps(run_tier(whole, a.out, a.seed, a.share, a.shut, danger), ensure_ascii=False, indent=1))

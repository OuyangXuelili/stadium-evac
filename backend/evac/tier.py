"""Chạy chung cả tầng đã ghép (join.py), người khu này sang được lối ra của khu khác (crossing.py):

python -m evac.tier <mặt bằng đã ghép .json> <file ra .sqlite> [--seed 1] [--share 1] [--shut A-3 ...]
                    [--fire trái dưới phải trên] [--fallen trái dưới phải trên [--led]] [--at 30]

--share: lấy ngẫu nhiên chừng này phần khán giả, cặp đi cùng được giữ nguyên. Vùng cháy và chỗ vật rơi tính bằng mét trên mặt bằng chung.
--led: đèn LED đổi hướng sau khi vật rơi, xem signs.py. Trên web thì chạy qua runs/tier.py.

Nhận: Place đã ghép, lối bị đóng, vùng cháy hoặc vật rơi, seed. Trả: file quỹ đạo và kết quả từng khu."""
import argparse
import json
import sqlite3
import sys
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from shapely import Polygon, box

from .movement.core import run as run_place
from .incidents.crossing import Blocked, chair_goals, close_doors, for_walkers, on_floor, open_spares, rows_of, with_corridor
from .layout.place import Place, from_dict
from .incidents.several import Part, Several
from .incidents.signs import Signs


class Closure(Part):
    """Vùng sàn mất đi giữa chừng, tọa độ trên mặt bằng chung."""

    def guide(self, place: Place, rng: np.random.Generator):
        on_floor(place, self.area, self.at)
        rows = place.ve.get("hang")
        if self.kind == "fallen":
            return Signs(for_walkers(place), self.area, self.at, rows, rng, self.led, facts={"at": self.at, "led": self.led, **self.facts}, skip=chair_goals(place))
        return Blocked(place, self.area, self.at, self.see, rows, self.air)


@dataclass(frozen=True)
class Closures:
    """Nhiều vùng cùng một lượt, có thể ở nhiều khu."""
    parts: list[Closure]

    def guide(self, place: Place, rng: np.random.Generator):
        return Several(place, self.parts, place.ve.get("hang") or rows_of(place), rng)


def thin(place: Place, share: float, rng: np.random.Generator) -> Place:
    """Lấy một phần khán giả. Hai người đi cùng thì cùng được lấy hoặc cùng bỏ, xe lăn giữ đủ."""
    keep = set()
    for i, p in enumerate(place.nguoi):
        if p.than or (p.di_cung is None or i < p.di_cung) and rng.random() < share:
            keep |= {i} if p.di_cung is None else {i, p.di_cung}
    order = {i: k for k, i in enumerate(sorted(keep))}
    return replace(place, nguoi=[replace(p, di_cung=order.get(p.di_cung)) for p in (place.nguoi[i] for i in order)])


def lost_stairs(place: Place, closure: "Closure | Closures") -> set[str]:
    """Mã các khu có cầu thang nằm trong vùng cháy hoặc vật rơi."""
    areas = [c.area for c in getattr(closure, "parts", [closure])]
    return {n.split("-")[0] for n, s in place.doan.items() if "-thang-" in n and any(Polygon(s.vung).intersects(a) for a in areas)}


def summary(place: Place, before: Place, db: Path, beyond: dict[str, float] | None = None) -> dict:
    """Kết quả từng khu, tính theo khu người đó ngồi. before: cùng danh sách người, trước khi có ai đổi lối.
    beyond: {lối: số mét từ vạch tính giờ tới chỗ mà mốc thời gian của khu áp dụng}. Có thì thêm at_limit, là giờ ước tính
    người cuối tới chỗ đó: đi tiếp bằng tốc độ riêng của từng người, chưa tính chỗ đông."""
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
            if beyond and any(code(d) == name for d in beyond):
                area["at_limit"] = max(area.get("at_limit", 0.0), round(last[int(a)] + beyond.get(goals[a], 0.0) / notes["speed"][a], 1))
    hidden = set(place.ve.get("du_phong", [])) & set(place.chan)
    return {"areas": areas, "chairs_waiting": place.ve.get("xe_lan_cho", 0),
            "exits": {d: sum(g == d and int(a) not in inside for a, g in goals.items()) for d in place.dich if d not in hidden}}


def prepare(place: Place, rng: np.random.Generator, share: float = 1.0, shut: list[str] = ()) -> tuple[Place, Place]:
    """(trước khi có ai đổi lối, sau khi đóng các lối shut). Báo lỗi ở đây thì chưa tốn giờ mô phỏng nào."""
    base = with_corridor(thin(place, share, rng) if share < 1 else place, [tuple(b) for b in place.ve.get("noi", [])])
    return base, close_doors(base, list(shut), place.ve.get("hang")) if shut else base


def run_tier(place: Place, out: Path, seed: int = 1, share: float = 1.0, shut: list[str] = (), closure: Closure | Closures | None = None,
             limit: float = 900, on_progress: Callable[[float, int], None] | None = None, beyond: dict[str, float] | None = None,
             choose: bool = False) -> dict:
    """choose: mỗi người tự chọn lối theo chỗ đông, xem movement/choosing.py. Không thì đi lối gần nhất hoặc theo phiếu tới cùng."""
    rng = np.random.default_rng(seed)
    base, used = prepare(place, rng, share, shut)
    if closure:
        used = open_spares(used, lost_stairs(used, closure))
    guide = closure and closure.guide(used, np.random.default_rng(seed + 10_000))
    result = run_place(used, out, rng, limit=limit, incident=guide, on_progress=on_progress, choose=choose)
    notes = json.loads(out.with_suffix(".json").read_text())
    if len(used.nguoi) < len(base.nguoi):  # xe lăn chờ tại khoang không có trong lượt chạy
        base = replace(base, nguoi=[p for p in base.nguoi if p.dich not in used.chan or not p.than])
    return {"seed": seed, "people": len(used.nguoi), "remaining": result.remaining, "total_time": round(result.total_time, 1), "switched": result.switched,
            **summary(used, base, out, beyond), "incident": notes.get("incident")}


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

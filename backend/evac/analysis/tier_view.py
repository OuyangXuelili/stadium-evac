"""Chia lượt chạy chung cả tầng về từng khu, để web chiếu bằng đúng mô hình 3D của khu đó và tìm chỗ ùn trong từng khu.

Ai đang đứng trên sàn khu nào thì tính cho khu đó, dù ngồi ở khu khác; đang ở hành lang nối thì tính cho khu gần nhất.

Nhận: Place đã ghép, file quỹ đạo, Stand của từng khu. Trả: khung hình, chỗ ùn, vùng bị chặn, đèn của từng khu, tọa độ riêng của khu."""
from pathlib import Path

import numpy as np
import shapely

from . import hotspots
from ..audience import GROUPS
from ..layout.place import Place
from ..layout.stand import Stand
from .viewer import moving


def area_at(place: Place, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Mã khu của từng điểm trên mặt bằng chung."""
    codes, points = list(place.ve["san"]), shapely.points(x, y)
    floors = [shapely.Polygon(f["ngoai"], f["lo"]) for f in place.ve["san"].values()]
    for f in floors:
        shapely.prepare(f)
    found = np.full(len(x), -1)
    for i, f in enumerate(floors):
        found[(found < 0) & shapely.contains_xy(f, x, y)] = i
    lost = np.flatnonzero(found < 0)  # hành lang nối, hoặc đứng sát mép sàn
    if len(lost):
        found[lost] = np.argmin([shapely.distance(f, points[lost]) for f in floors], axis=0)
    return np.array(codes)[found]


def to_local(place: Place, code: str, x, y):
    """Tọa độ trên mặt bằng chung sang tọa độ riêng của khu, ngược với Part.at ở join.py."""
    x0, y0, turn = place.ve["dat"][code]
    s = -1 if turn else 1
    return s * (np.asarray(x) - x0), s * (np.asarray(y) - y0)


def _incident(place: Place, seen: dict) -> dict[str, dict]:
    """{khu: vùng bị chặn và các đèn nằm trong khu}. Khu không có gì thì không có mặt.
    Nhiều chỗ bị chặn (several.py) thì mỗi khu có items, stages như trong báo cáo, chỉ gồm phần nằm trong khu."""
    if seen.get("kind") == "several":
        out = {}
        empty = lambda: {"area": [], "leds": [], "items": [], "stages": [{**s, "leds": []} for s in seen["stages"]]}  # noqa: E731
        for item in seen["items"]:
            for code, part in _incident(place, item).items():
                out.setdefault(code, empty())["items"].append(item | {"area": part["area"]})
        for i, stage in enumerate(seen["stages"]):
            for code, part in _incident(place, {"leds": stage["leds"]}).items():
                out.setdefault(code, empty())["stages"][i]["leds"] = part["leds"]
        return out
    out = {}
    if seen.get("area"):
        ring = np.array(seen["area"])
        code = str(area_at(place, *np.array(shapely.Polygon(ring).representative_point().coords).T)[0])
        out[code] = {"area": np.column_stack(to_local(place, code, *ring.T)).round(3).tolist(), "leds": []}
    lamps = seen.get("leds") or []
    codes = area_at(place, *np.array([lamp["at"] for lamp in lamps]).T) if lamps else []
    for lamp, code in zip(lamps, codes):
        s = -1 if place.ve["dat"][code][2] else 1
        at = [round(float(v), 2) for v in to_local(place, code, *lamp["at"])]
        out.setdefault(str(code), {"area": [], "leds": []})["leds"].append(lamp | {"at": at, "dir": [s * v for v in lamp["dir"]]})
    return out


def analyse_tier(place: Place, db: Path, stands: dict[str, Stand]) -> dict:
    traj, data, notes, fps = moving(db)
    group = {int(a): GROUPS.index(g) for a, g in notes["group"].items()}
    ends = traj.data.sort_values("frame").groupby("id").last()
    stuck = ends.loc[[a for a in notes["stuck"] if a not in notes.get("hit", []) + notes.get("down", [])]]
    where, held = area_at(place, data.x.to_numpy(), data.y.to_numpy()), area_at(place, stuck.x.to_numpy(), stuck.y.to_numpy()) if len(stuck) else np.array([])
    count, frames, queues = int(data.frame.max()) + 1, {}, {}
    for code, stand in stands.items():
        here = data[where == code]
        x, y = to_local(place, code, here.x, here.y)
        film = frames[code] = [[] for _ in range(count)]
        for a, f, px, py, s in zip(here.id, here.frame, x.round(2), y.round(2), here.stuck):
            film[int(f)].append([float(px), float(py), int(s), *([group[a]] if group else [])])
        mine = stuck[held == code] if len(stuck) else stuck
        queues[code] = hotspots.find(stand, here.frame, x, y, here.stuck, fps, list(zip(*to_local(place, code, mine.x, mine.y))))
    seen = notes.get("incident")
    return {"fps": fps, "frames": frames, "hotspots": queues, "incident": seen and {**seen, "by_area": _incident(place, seen)}}

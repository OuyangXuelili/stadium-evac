"""Chạy chung cả tầng đã ghép (join.py), người khu này sang được lối ra của khu khác (crossing.py):

python -m evac.tier <mặt bằng đã ghép .json> <file ra .sqlite> [--seed 1] [--share 1] [--shut A-3 ...]
                    [--fire trái dưới phải trên] [--at 30]

--share: lấy ngẫu nhiên chừng này phần khán giả, cặp đi cùng được giữ nguyên. Vùng cháy tính bằng mét trên mặt bằng chung.

Nhận: Place đã ghép, lối bị đóng, vùng cháy, seed. Trả: file quỹ đạo và kết quả từng khu."""
import argparse
import json
import sqlite3
import sys
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import numpy as np
from shapely import box

from .core import run as run_place
from .crossing import Blocked, close_doors, with_corridor
from .place import Place, from_dict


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
    areas = {}
    for a, p in zip(notes["zone"], before.nguoi):  # lõi ghi người theo đúng thứ tự trong danh sách
        area = areas.setdefault(code(p.khu), {"people": 0, "remaining": 0, "to_other": 0, "last_out": 0.0, "limit": limits.get(code(p.khu))})
        area["people"] += 1
        if int(a) in inside:
            area["remaining"] += 1
        else:
            area["last_out"] = max(area["last_out"], round(last[int(a)], 1))
            area["to_other"] += code(goals[a]) != code(p.dich)
    return {"areas": areas, "chairs_waiting": place.ve.get("xe_lan_cho", 0),
            "exits": {d: sum(g == d and int(a) not in inside for a, g in goals.items()) for d in place.dich}}


def run_tier(place: Place, out: Path, seed: int = 1, share: float = 1.0, shut: list[str] = (),
             fire: tuple[float, float, float, float] | None = None, at: float = 30.0, limit: float = 900) -> dict:
    """fire: (trái, dưới, phải, trên) trên mặt bằng chung, chặn từ giây `at`."""
    rng, rows = np.random.default_rng(seed), place.ve.get("hang")
    base = with_corridor(thin(place, share, rng) if share < 1 else place, [tuple(b) for b in place.ve.get("noi", [])])
    used = close_doors(base, list(shut), rows) if shut else base
    blocked = Blocked(used, box(*fire), at, levels=rows) if fire else None
    result = run_place(used, out, rng, limit=limit, incident=blocked)
    notes = json.loads(out.with_suffix(".json").read_text())
    if len(used.nguoi) < len(base.nguoi):  # xe lăn chờ tại khoang không có trong lượt chạy
        base = replace(base, nguoi=[p for p in base.nguoi if p.dich not in used.chan or not p.than])
    return {"seed": seed, "people": len(used.nguoi), "remaining": result.remaining, "total_time": round(result.total_time, 1),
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
    ask.add_argument("--at", type=float, default=30.0)
    a = ask.parse_args()
    whole = from_dict(json.loads(a.place.read_text(encoding="utf-8")))
    print(json.dumps(run_tier(whole, a.out, a.seed, a.share, a.shut, a.fire, a.at), ensure_ascii=False, indent=1))

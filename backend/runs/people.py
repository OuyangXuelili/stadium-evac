"""Kết quả theo từng nhóm người của một lượt chạy cả khán đài: nhóm tuổi, người cần đi kèm, cặp đi cùng, khối ghế nào ra cửa nào, đợt nào ra lúc mấy.

Tính từ quỹ đạo gốc, trước khi file đó bị xóa. Cách đếm giống kịch bản một khu, dùng chung hàm ở evac/analysis/viewer.py.

Nhận: file quỹ đạo và mặt bằng đã ghép. Trả: các mục ghi thêm vào runs.summary."""
import json
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

import pandas as pd

from evac.analysis.viewer import APART, _by_group, _gaps
from evac.layout.place import Place


def split(db: Path, place: Place) -> dict:
    notes = json.loads(db.with_suffix(".json").read_text())
    beside = sorted({a for pair in notes["pairs"] for a in pair})
    with closing(sqlite3.connect(db)) as s:
        fps = float(s.execute("SELECT value FROM metadata WHERE key = 'fps'").fetchone()[0])
        last = {int(a): f / fps for a, f in s.execute("SELECT id, MAX(frame) FROM trajectory_data GROUP BY id")}
        # chỉ đọc đường đi của người có đôi, vì cả khán đài là hàng triệu dòng
        tracks = pd.concat([pd.read_sql_query(
            f"SELECT frame, id, pos_x AS x, pos_y AS y FROM trajectory_data WHERE id IN ({','.join('?' * len(some))})", s, params=some)
            for some in (beside[i:i + 500] for i in range(0, len(beside), 500))]) if beside else None
    gaps = _gaps(tracks, notes["pairs"]) if beside else {}
    stuck, zones, waves = set(notes["stuck"]), defaultdict(Counter), defaultdict(list)
    for (a, zone), p in zip(notes["zone"].items(), place.nguoi, strict=True):
        left = int(a) not in stuck
        zones[zone][notes["goal"][a] if left else "chưa ra"] += 1
        waves[p.tre].append(last[int(a)] if left else None)
    groups = _by_group(last, notes, gaps)
    for g in groups.values():
        g["total_time"], g["t95"] = (v if v is None else round(v, 1) for v in (g["total_time"], g["t95"]))
    out = {"groups": groups, "zones": {z: dict(c.most_common()) for z, c in sorted(zones.items())},
           "pairs": {"count": len(gaps), "max_gap": round(max(gaps.values()), 1), "apart": sum(g > APART for g in gaps.values())} if gaps else None}
    if len(waves) > 1:  # có đợt ra trước, đợt ra sau
        out["waves"] = [{"wait": w, "people": len(t), "remaining": t.count(None), "last_out": round(max((x for x in t if x is not None), default=0.0), 1)}
                        for w, t in sorted(waves.items())]
    return out

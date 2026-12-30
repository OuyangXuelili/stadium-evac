"""Doi chieu voi thi nghiem khan dai o ESPRIT arena: uv run python -m scripts.validate

300 nguoi, cau thang 1,2 m, hang ghe 0,6 m, loi ra 2,4 m, thoat het sau 185 giay.
Nguon: luan van Lund (recordOId=9159312), tr. 35-44, dung du lieu cua Julich.
Dung lai gan dung: 12 hang, mot cau thang, loi ra ngay chan cau thang.
"""
import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

from evac.simulate import run
from evac.layout.stand import StandSpec, build_stand

MEASURED = 185


def trial(seed):
    stand = build_stand(StandSpec(rows=12, aisles=1, seats_per_side=13, concourse_depth=1.5, doors=1, door_width=2.4))
    # bo 12 ghe xa loi di nhat de con dung 300 nguoi
    middle = stand.width / 2
    seats = sorted(stand.seats, key=lambda p: abs(p[0] - middle))[:300]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        return seed, run(replace(stand, seats=seats), ["1"], Path(tmp) / "v.sqlite",
                         seed=seed, react=False, limit=360, stall=30)


if __name__ == "__main__":
    print(f"Do that: {MEASURED} giay")
    with ProcessPoolExecutor(3) as pool:
        for seed, r in pool.map(trial, [1, 2, 3]):
            print(f"luot {seed}: {r.total_time:.0f} giay ({r.total_time / MEASURED - 1:+.0%}), con {r.remaining}", flush=True)

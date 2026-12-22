"""Doi chieu tren mat bang khan dai duoi ESPRIT arena (KB-01): uv run python -m scripts.validate_esprit

Mat bang o docs/kich-ban.md. So hang, so ghe dem tu anh; be rong theo Hinh 6 luan van Lund.
Khac validate.py: khan gia ngoi lech mot ben cau thang, cua ham nam canh chan cau thang.
"""
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from shapely import box, unary_union

from evac.simulate import run
from evac.stand import Stand

MEASURED = 185
ROWS, LEFT, RIGHT_ROWS, RIGHT = 18, 14, 12, 4
PITCH, CLEAR, SEAT = 0.8, 0.6, 0.5  # khoang cach hang va ghe la gia dinh


def esprit():
    left, right = 7.4, 8.6  # hai mep cau thang rong 1,2 m
    door = right + 0.3, right + 2.7  # cua ham rong 2,4 m
    top = ROWS * PITCH
    parts = [box(left, -0.1, right, top), box(0, -1.2, door[1], 0), box(door[0], -0.1, door[1], 3.6)]
    seats = []
    for r in range(ROWS):
        y = r * PITCH + PITCH / 2
        parts.append(box(left - LEFT * SEAT - 0.1, y - CLEAR / 2, left + 0.01, y + CLEAR / 2))
        seats += [(left - SEAT * (s + 0.5), y) for s in range(LEFT)]
        if r >= ROWS - RIGHT_ROWS:  # khoi ghe nho nam phia tren cua ham
            parts.append(box(right - 0.01, y - CLEAR / 2, right + RIGHT * SEAT + 0.1, y + CLEAR / 2))
            seats += [(right + SEAT * (s + 0.5), y) for s in range(RIGHT)]
    exits = {"1": box(door[0], 3.1, door[1], 3.6)}
    return Stand(unary_union(parts), [box(left, 0, right, top)], seats, exits, door[1], 1.2)


def trial(seed):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        return seed, run(esprit(), ["1"], Path(tmp) / "v.sqlite", seed=seed, react=False, limit=500, stall=30)


if __name__ == "__main__":
    print(f"Do that: {MEASURED} giay")
    with ProcessPoolExecutor(3) as pool:
        for seed, r in pool.map(trial, [1, 2, 3]):
            print(f"luot {seed}: {r.total_time:.1f} giay ({r.total_time / MEASURED - 1:+.0%}), con {r.remaining}", flush=True)

"""So với thực tế ở ESPRIT arena, KB-01 đến KB-04: uv run python -m scripts.validate_esprit [số lượt] [kịch bản...]

Mặt bằng ở docs/kich-ban.md. Số hàng, số ghế đếm từ ảnh; bề rộng theo Hình 6 luận văn Lund.
KB-01 đã dùng để chỉnh mô hình. KB-02, 03, 04 thì chưa, nên không được sửa thông số theo ba ca này.
Đạt khi trung bình lệch không quá 10% so với từng lần đo thực tế và mọi lượt còn 0 người.
"""
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from statistics import fmean, stdev

from shapely import box, unary_union

from evac.simulate import run
from evac.stand import Stand

# kịch bản: (cứ mấy ghế ngồi một người, các lần đo thực tế tính bằng giây)
CASES = {"KB-01": (1, (188, 179)), "KB-02": (2, (107,)), "KB-03": (3, (79,)), "KB-04": (4, (64,))}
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


def trial(job):
    case, seed = job
    stand = esprit()
    # nguồn không ghi ghế nào bỏ trống; giả định đếm lần lượt theo từng hàng
    stand = replace(stand, seats=stand.seats[::CASES[case][0]])
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        return case, seed, run(stand, ["1"], Path(tmp) / "v.sqlite", seed=seed, react=False, limit=500, stall=30)


if __name__ == "__main__":
    repeats = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    cases = sys.argv[2:] or list(CASES)
    times, left = {c: [] for c in cases}, 0
    with ProcessPoolExecutor(1 if repeats > 3 else 3) as pool:
        for case, seed, r in pool.map(trial, [(c, s + 1) for c in cases for s in range(repeats)]):
            print(f"{case} seed {seed}: {r.total_time:.2f} giây, còn {r.remaining}", flush=True)
            times[case].append(r.total_time)
            left += r.remaining
    for case, t in times.items():
        real = CASES[case][1]
        off = [fmean(t) / m - 1 for m in real]
        print(f"{case}: trung bình {fmean(t):.1f}, độ lệch chuẩn {stdev(t) if len(t) > 1 else 0:.1f}, thực tế {real},",
              "lệch", ", ".join(f"{o:+.1%}" for o in off), "->", "đạt" if max(map(abs, off)) <= .1 else "KHÔNG ĐẠT")
    print("Tổng số người kẹt:", left)

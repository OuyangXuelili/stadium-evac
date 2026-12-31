"""So với thực tế ở ESPRIT arena, thí nghiệm 1 đến 4: uv run python -m scripts.validate_esprit [số lượt] [số thí nghiệm...]

Mặt bằng ở docs/kich-ban.md. Số hàng, số ghế đếm từ bản vẽ; bề rộng theo Hình 6 luận văn Lund.
Chỉ thí nghiệm 1 được dùng để chỉnh khoảng cách giữa người với người. Không sửa thông số cho vừa thí nghiệm 2, 3, 4.
Đạt khi trung bình lệch không quá 10% so với từng lần đo thực tế và mọi lượt còn 0 người.
"""
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from statistics import fmean, stdev

import numpy as np
from shapely import box, unary_union

from evac.audience import PARAMS
from evac.simulate import run
from evac.layout.stand import Stand

# số thí nghiệm: (cứ mấy ghế ngồi một người, các lần đo thực tế tính bằng giây)
CASES = {"1": (1, (188, 179)), "2": (2, (107,)), "3": (3, (79,)), "4": (4, (64,))}
ROWS, LEFT, RIGHT_ROWS, RIGHT = 19, 14, 10, 4  # suy ra: đếm trên bản vẽ HERMES, trang 13: 306 ghế cho 300 người
PEOPLE = 300
# Mọi người đi như người lớn trong thong_so/khan_dai.json, cùng bộ số dùng cho khán đài thật.
# Tốc độ tự do của chính người tham gia (1,55 m/s ở hành lang, Burghardt 2013, trang 42; 1,02 m/s xuống bậc, quỹ đạo TU14)
# làm thí nghiệm 2, 3, 4 nhanh hơn thực tế 14 đến 17%, xem docs/kiem-chung.md.
ADULT = PARAMS["nhom"]["adult"]
WALK, STEPS = [*ADULT["toc_do"], *PARAMS["toc_do_trong_khoang"]], ADULT["toc_do_bac"]["xuong"] / ADULT["toc_do"][0]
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
    # nguồn không ghi ghế nào bỏ trống; giả định đếm lần lượt theo từng hàng, rồi bỏ ngẫu nhiên phần dư
    each = CASES[case][0]
    seats = stand.seats[::each]
    keep = sorted(np.random.default_rng(1000 + seed).choice(len(seats), PEOPLE // each, replace=False))
    stand = replace(stand, seats=[seats[i] for i in keep])
    params = PARAMS | {"toc_do_chung": WALK, "he_so_tren_bac": STEPS}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        return case, seed, run(stand, ["1"], Path(tmp) / "v.sqlite", seed=seed, react=False, limit=500, stall=30,
                               params=params, way="xuong")


if __name__ == "__main__":
    repeats = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    cases = sys.argv[2:] or list(CASES)
    times, left = {c: [] for c in cases}, 0
    with ProcessPoolExecutor(1 if repeats > 3 else 3) as pool:
        for case, seed, r in pool.map(trial, [(c, s + 1) for c in cases for s in range(repeats)]):
            print(f"Thí nghiệm {case} seed {seed}: {r.total_time:.2f} giây, còn {r.remaining}", flush=True)
            times[case].append(r.total_time)
            left += r.remaining
    for case, t in times.items():
        real = CASES[case][1]
        off = [fmean(t) / m - 1 for m in real]
        print(f"Thí nghiệm {case}: trung bình {fmean(t):.1f}, độ lệch chuẩn {stdev(t) if len(t) > 1 else 0:.1f}, thực tế {real},",
              "lệch", ", ".join(f"{o:+.1%}" for o in off), "->", "đạt" if max(map(abs, off)) <= .1 else "KHÔNG ĐẠT")
    print("Tổng số người kẹt:", left)

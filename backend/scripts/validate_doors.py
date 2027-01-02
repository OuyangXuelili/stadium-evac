"""Hai ca chia nhóm tuổi (tuoi) và đóng một cánh cửa (MU11, MU16, MU21, MU24) ở ESPRIT arena: python -m scripts.validate_doors [số lượt] [ca...]

Thông số giữ nguyên như thí nghiệm 1 đến 4, không chỉnh cho vừa ca nào. Ca chia nhóm tuổi không có số đo thật, chỉ để so với thí nghiệm 1.
Ca đóng cánh cửa dựng theo Hình 2 và Hình 3 tài liệu HERMES (trang 8, 9): hai lối bậc ở hai bên cửa hầm.
Bốn ca cùng một khán đài: MU11, MU16 có người ở ba hàng dưới đi lên bằng lối bậc giữa; MU21, MU24 thì ba hàng đó chuyển lên trên.
Có nguồn: cửa hai cánh rộng 2,4 m, đóng một cánh còn 1,2 m; hàng ghế sâu 0,8 m; lối bậc rộng 1,2 m (Thomas 2011, trang 21 và 22;
Burghardt 2013, trang 59 và 97). Giả định: số ghế mỗi hàng lấy vừa đủ 300 người; lối bậc cách cửa hầm 0,3 m, trong khi Thomas ghi
ở giữa có sáu hàng, mỗi hàng hai ghế.
"""
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from statistics import fmean, stdev

import numpy as np
from shapely import box, unary_union

from evac.audience import PARAMS, Person
from evac.movement.core import run as run_place
from evac.layout.place import Dich, Diem, Doan, Nguoi, Place, ring
from evac.simulate import run
from audience.headcount import mix

from .validate_esprit import CLEAR, PEOPLE, PITCH, SEAT, esprit

AGES = {"adult": 159, "young": 87, "older": 36, "child": 18}  # tỷ lệ của Chin và cộng sự, trang 12, quy ra 300 người
# ca: (có ba hàng ghế dưới, đóng một cánh, số đo thật tính bằng giây)
DOORS = {"MU11": (True, False, 94), "MU16": (True, True, 138), "MU21": (False, False, 113), "MU24": (False, True, 143)}
DOOR, GAP, STAIR, FRONT = 2.4, 0.3, 1.2, 1.2  # mét, như esprit()
UPPER, LOWER, ABOVE = 10, 3, 6  # số hàng; từ hàng thứ ABOVE trở lên mới có ghế ở ngay trên cửa hầm


def layout(lower: bool):
    """(vùng đi được, [(ghế, lối bậc)]) với trục giữa cửa hầm ở x = 0 và chân lối bậc ở y = 0."""
    near, far = DOOR / 2 + GAP, DOOR / 2 + GAP + STAIR  # hai mép của lối bậc
    middle = int(2 * near / SEAT)
    for n in range(1, 40):  # số ghế mỗi hàng, tính từ lối bậc ra ngoài
        rows, seats = UPPER if lower else UPPER + LOWER, []
        for r in range(rows):
            y = r * PITCH + PITCH / 2
            seats += [((s * (far + SEAT * (i + 0.5)), y), "trai" if s < 0 else "phai") for s in (-1, 1) for i in range(n)]
            if ABOVE <= r < UPPER:
                xs = [SEAT * (i + 0.5 - middle / 2) for i in range(middle)]
                seats += [((x, y), "trai" if x < 0 else "phai") for x in xs]
        edge = far + n * SEAT + 0.1
        if lower:
            count = int((edge - 0.1 - STAIR / 2) / SEAT)
            seats += [((s * (STAIR / 2 + SEAT * (i + 0.5)), -FRONT - PITCH * (r + 0.5)), "duoi")
                      for r in range(LOWER) for s in (-1, 1) for i in range(count)]
        if len(seats) >= PEOPLE:
            break
    top = rows * PITCH
    parts = [box(-far, -FRONT, far, 0), box(-DOOR / 2, -0.1, DOOR / 2, 3.6)]
    parts += [box(min(s * near, s * far), -0.1, max(s * near, s * far), top) for s in (-1, 1)]
    if lower:
        parts.append(box(-STAIR / 2, -FRONT - LOWER * PITCH, STAIR / 2, -FRONT + 0.1))
    for y in {y for (_, y), _ in seats}:
        half = box(0, y - CLEAR / 2, edge, y + CLEAR / 2)
        inner = 0 if y < 0 or ABOVE * PITCH < y < UPPER * PITCH else far - 0.01
        parts += [box(inner, *half.bounds[1:]), box(-edge, half.bounds[1], -inner, half.bounds[3])]
    return unary_union(parts), seats, top, (near + far) / 2


def place_of(case: str, seed: int) -> Place:
    lower, shut, _ = DOORS[case]
    area, seats, top, lane = layout(lower)
    keep = sorted(np.random.default_rng(1000 + seed).choice(len(seats), PEOPLE, replace=False))
    points = {"cua": Diem((0, 0), 0.0), "duoi-dau": Diem((0, -FRONT - LOWER * PITCH), 0.0), "duoi-chan": Diem((0, -FRONT - 0.2), 0.0)}
    parts, centre = {}, {"trai": -lane, "phai": lane, "duoi": 0.0}
    for name in ("trai", "phai"):
        x = centre[name]
        points |= {f"{name}-dau": Diem((x, top), 0.0), f"{name}-chan": Diem((x, 0.2), 0.0)}
        parts[name] = Doan(f"{name}-dau", f"{name}-chan", STAIR, "bac", ring(box(x - STAIR / 2, 0, x + STAIR / 2, top))["ngoai"], "xuong")
    if lower:
        parts["duoi"] = Doan("duoi-dau", "duoi-chan", STAIR, "bac",
                             ring(box(-STAIR / 2, -FRONT - LOWER * PITCH, STAIR / 2, -FRONT))["ngoai"], "len")
    if shut:  # cánh trái đóng, chặn nửa trái ngay cuối cửa hầm
        area = area.difference(box(-DOOR / 2 - 0.01, 2.6, 0, 3.7))
    goal = box(0 if shut else -DOOR / 2, 3.1, DOOR / 2, 3.6)
    people = [Nguoi(tuple(map(float, seats[i][0])), (centre[seats[i][1]], float(seats[i][0][1])), seats[i][1], [seats[i][1]], "1", "adult") for i in keep]
    return Place(ten=case, loai="thi-nghiem", vung=ring(area), diem=points, doan=parts, dich={"1": Dich("cua", ring(goal)["ngoai"])},
                 nguoi=people, thong_so=PARAMS)


def ages(seed: int):
    """Khán đài và khán giả ca chia nhóm tuổi: ngồi đúng 300 ghế của thí nghiệm 1 cùng seed, chỉ khác là có nhóm tuổi."""
    stand = esprit()
    keep = sorted(int(i) for i in np.random.default_rng(1000 + seed).choice(len(stand.seats), PEOPLE, replace=False))
    stand = replace(stand, seats=[stand.seats[i] for i in keep])
    return stand, [Person(p["seat"], p["group"], p["mate"]) for p in mix(stand, AGES, seed=seed)]


def trial(job):
    case, seed = job
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        out = Path(tmp) / "v.sqlite"
        if case == "tuoi":
            stand, people = ages(seed)
            r = run(stand, ["1"], out, seed=seed, react=False, limit=600, stall=30, way="xuong", audience=people)
        else:
            r = run_place(place_of(case, seed), out, np.random.default_rng(seed), react=False, limit=600, stall=30)
        return case, seed, r


if __name__ == "__main__":
    repeats = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    cases = sys.argv[2:] or ["tuoi", *DOORS]
    times, left = {c: [] for c in cases}, 0
    with ProcessPoolExecutor(1 if repeats > 3 else 2) as pool:
        for case, seed, r in pool.map(trial, [(c, s + 1) for c in cases for s in range(repeats)]):
            print(f"{case} seed {seed}: {r.total_time:.2f} giây, còn {r.remaining}", flush=True)
            times[case].append(r.total_time)
            left += r.remaining
    for case, t in times.items():
        spread = f"{case}: trung bình {fmean(t):.1f}, độ lệch chuẩn {stdev(t) if len(t) > 1 else 0:.1f}"
        if case in DOORS:
            off = fmean(t) / DOORS[case][2] - 1
            print(f"{spread}, thực tế {DOORS[case][2]}, lệch {off:+.1%} ->", "đạt" if abs(off) <= .1 else "KHÔNG ĐẠT")
        else:
            print(f"{spread}, không có số đo thật")
    for name, a, b in (("Có người ở hàng dưới", "MU11", "MU16"), ("Không có người ở hàng dưới", "MU21", "MU24")):
        if a in times and b in times:
            print(f"{name}: đóng một cánh lâu thêm {fmean(times[b]) / fmean(times[a]) - 1:+.0%}, thực tế {DOORS[b][2] / DOORS[a][2] - 1:+.0%}")
    print("Tổng số người kẹt:", left)

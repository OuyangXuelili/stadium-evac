"""Khán giả: đánh số ghế, 6 nhóm, chia tỷ lệ và ghép cặp người đi kèm.

Tốc độ, tỷ lệ và nguồn của từng số nằm trong thong_so/khan_dai.json.

Nhận: mặt bằng, tỷ lệ nhóm hoặc danh sách khách. Trả: danh sách Person: ghế, nhóm, người đi cùng."""
import math
from dataclasses import dataclass

import numpy as np

from .params import load
from .layout.stand import Stand

PARAMS = load("khan_dai")
SPEEDS = {g: tuple(v["toc_do"]) for g, v in PARAMS["nhom"].items()}
SPEED_RANGE = tuple(PARAMS["toc_do_trong_khoang"])
GROUPS = (*SPEEDS, "wheelchair")
SHARES = {g: v["ty_le"] for g, v in PARAMS["nhom"].items() if "ty_le" in v}
ASSISTED = PARAMS["nhom"]["assisted"]["ty_le_rieng"]
NOTICE_DELAY = tuple(PARAMS["nhom"]["assisted"]["nhan_tre"])  # giây, nhận ra báo động chậm hơn


BESIDE = 2.0  # mét, giả định: xa hơn mức này không phải ngồi cạnh nhau. Hai ghế hai bên lối bậc cách chừng 1,7 m vẫn tính, hai bên cầu thang
# giữa hàng ghế cách hơn 4 m thì không, dù số ghế liền nhau


@dataclass(frozen=True)
class Person:
    seat: int  # vị trí trong Stand.seats
    group: str
    mate: int | None = None  # ghế của người đi cùng
    delay: float = 0.0  # giây được báo chậm hơn đợt đầu


def aisle_of(stand: Stand, x: float) -> int:
    return min(range(len(stand.lanes)), key=lambda i: abs(stand.lanes[i] - x))


def seat_labels(stand: Stand) -> list[tuple[int, int, int]]:
    """(khối, hàng, ghế) của từng ghế, đánh số từ 1. Hàng 1 gần lối ra nhất, ghế đếm từ trái."""
    blocks: dict[int, list[int]] = {}
    for i, (x, _) in enumerate(stand.seats):
        blocks.setdefault(aisle_of(stand, x), []).append(i)
    labels: dict[int, tuple[int, int, int]] = {}
    for block, members in blocks.items():
        members.sort(key=lambda i: stand.seats[i][1])
        rows = [[members[0]]]
        for i in members[1:]:
            if stand.seats[i][1] - stand.seats[rows[-1][0]][1] > 0.2:
                rows.append([])
            rows[-1].append(i)
        for r, row in enumerate(rows, 1):
            for s, i in enumerate(sorted(row, key=lambda i: stand.seats[i][0]), 1):
                labels[i] = (block + 1, r, s)
    return [labels[i] for i in range(len(stand.seats))]


def split(total: int) -> dict[str, int]:
    """Số người mỗi nhóm khi không có vé. Phần dư chia cho nhóm có phần lẻ lớn nhất."""
    counts = {"assisted": round(total * ASSISTED)}
    rest = total - counts["assisted"]
    exact = {g: rest * share for g, share in SHARES.items()}
    counts |= {g: int(v) for g, v in exact.items()}
    for g in sorted(exact, key=lambda g: counts[g] - exact[g])[:rest - sum(counts[g] for g in SHARES)]:
        counts[g] += 1
    return counts


def by_share(stand: Stand, seats: list[int] | None = None, seed: int = 1) -> list[Person]:
    """Chia nhóm theo tỷ lệ. Trẻ em và người cần đi kèm được xếp cạnh một người lớn."""
    rng = np.random.default_rng(seed)
    seats = list(range(len(stand.seats))) if seats is None else sorted(seats)
    counts, labels = split(len(seats)), seat_labels(stand)
    taken = set(seats)
    beside = {labels[i]: i for i in seats}
    group: dict[int, str] = {}
    mate: dict[int, int] = {}
    order = [int(i) for i in rng.permutation(seats)]
    needy = ["assisted"] * counts["assisted"] + ["child"] * counts["child"]
    for kind in needy:
        for i in order:
            block, row, n = labels[i]
            near = next((beside[k] for k in ((block, row, n + 1), (block, row, n - 1))
                         if k in beside and beside[k] not in group and math.dist(stand.seats[i], stand.seats[beside[k]]) <= BESIDE), None)
            if i not in group and near is not None:
                group[i], group[near] = kind, "adult"
                mate[i], mate[near] = near, i
                break
        else:  # không còn hai ghế cạnh nhau
            i = next(i for i in order if i not in group)
            group[i] = kind
    left = [i for i in order if i not in group]
    escorts = sum(g == "adult" for g in group.values())
    kinds = (["young"] * counts["young"] + ["older"] * counts["older"]
             + ["adult"] * max(0, counts["adult"] - escorts))
    kinds = (kinds + ["adult"] * len(left))[:len(left)]
    group |= dict(zip(left, kinds))
    return [Person(i, group[i], mate.get(i)) for i in sorted(taken)]


def draw_speeds(groups: list[str], rng) -> np.ndarray:
    mean, spread = np.array([SPEEDS[g] for g in groups]).T
    return np.clip(rng.normal(mean, spread), *SPEED_RANGE)

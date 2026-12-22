"""Khan gia: danh so ghe, 6 nhom, chia ty le va ghep cap nguoi di kem.

Toc do (m/s, duong phang) va ty le bon nhom tuoi: Chin va cong su, dem o mot san Canada.
Nhom can nguoi di kem: Zhao va cong su, 2024, do o hoc sinh. Nguon day du: docs/bang-chung.md
"""
from dataclasses import dataclass

import numpy as np

from .stand import Stand

SPEEDS = {"adult": (1.05, 0.23), "young": (1.32, 0.51), "older": (0.92, 0.30),
          "child": (1.15, 0.23), "assisted": (1.30, 0.15)}
SPEED_RANGE = (0.5, 2.0)  # gia dinh: cat hai dau cua phan bo
GROUPS = (*SPEEDS, "wheelchair")
SHARES = {"adult": 0.53, "young": 0.29, "older": 0.12, "child": 0.06}
ASSISTED = 0.01  # ty le trong dan so, khong phai khan gia
NOTICE_DELAY = (5.6, 10.2)  # giay, nhom can nguoi di kem nhan ra bao dong cham hon


@dataclass(frozen=True)
class Person:
    seat: int  # vi tri trong Stand.seats
    group: str
    mate: int | None = None  # ghe cua nguoi di cung


def aisle_of(stand: Stand, x: float) -> int:
    return min(range(len(stand.lanes)), key=lambda i: abs(stand.lanes[i] - x))


def seat_labels(stand: Stand) -> list[tuple[int, int, int]]:
    """(khoi, hang, ghe) cua tung ghe, danh so tu 1. Hang 1 gan loi ra nhat, ghe dem tu trai."""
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
    """So nguoi moi nhom khi khong co ve. Phan du chia cho nhom co phan le lon nhat."""
    counts = {"assisted": round(total * ASSISTED)}
    rest = total - counts["assisted"]
    exact = {g: rest * share for g, share in SHARES.items()}
    counts |= {g: int(v) for g, v in exact.items()}
    for g in sorted(exact, key=lambda g: counts[g] - exact[g])[:rest - sum(counts[g] for g in SHARES)]:
        counts[g] += 1
    return counts


def by_share(stand: Stand, seats: list[int] | None = None, seed: int = 1) -> list[Person]:
    """Chia nhom theo ty le. Tre em va nguoi can di kem duoc xep canh mot nguoi lon."""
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
                         if k in beside and beside[k] not in group), None)
            if i not in group and near is not None:
                group[i], group[near] = kind, "adult"
                mate[i], mate[near] = near, i
                break
        else:  # khong con hai ghe canh nhau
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

"""Đọc lại file chiếu của lượt chạy cả khán đài: ai ngồi đâu, ra cửa nào, giây thứ mấy. Không chạy lại mô phỏng.

File chiếu không ghi tên từng người, chỉ ghi vị trí. Hai khung liền nhau được ghép sao cho mỗi người đi quãng ngắn nhất so với chỗ đoán trước,
gần như giữ nguyên thứ tự trong danh sách, và người biến mất phải ở gần cửa. Đã so với quỹ đạo gốc, xem tests/test_tracks.py.

Nhận: file chiếu, mặt bằng đã ghép, người ngồi ở đâu lúc đầu. Trả: một dòng cho mỗi người."""
import gzip
import json
from pathlib import Path

import numpy as np
import shapely
from scipy.optimize import linear_sum_assignment
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import min_weight_full_bipartite_matching
from scipy.spatial import cKDTree

from evac.audience import GROUPS
from evac.layout.join import Part
from evac.layout.place import Place

NEAR = 3.0  # mét: giữa hai khung không ai đi xa hơn mức này
SURE = 0.5  # mét: lệch chỗ đoán quá mức này thì phải ghép lại
OTHER = 6.0  # mét, phạt khi ghép hai người khác nhóm tuổi
REACH = 1.5  # mét: khung trước còn cách cửa chừng này thì khung sau đã ra xong
STEEP, CAP = 4.0, 60.0  # biến mất ở xa cửa hơn mức trên: phạt mấy lần quãng đường còn thiếu, và nhiều nhất bao nhiêu


def _match(old: np.ndarray, new: np.ndarray, gone: np.ndarray, was=0, now_in=0) -> np.ndarray:
    """Vị trí trong old của từng người trong new. old, new: [x, y, nhóm]. gone: giá phải trả nếu người đó biến mất.
    was, now_in: số thứ tự khu của từng người ở khung trước và khung này, vì thứ tự trong danh sách chỉ giữ nguyên trong một khu."""
    if len(old) < len(new):
        raise ValueError("Khung sau đông hơn khung trước, file chiếu không đọc được")
    was, now_in, picked = np.broadcast_to(was, len(old)), np.broadcast_to(now_in, len(new)), np.full(len(new), -1)
    for c in np.unique(now_in):
        a, b = np.flatnonzero(was == c), np.flatnonzero(now_in == c)
        if len(a) >= len(b):
            a = a[_in_order(old[a], new[b])]
        else:  # có người khu khác vừa sang
            b = b[_in_order(new[b], old[a])]
        sure = _cost(old[a], new[b]) <= SURE
        picked[b[sure]] = a[sure]
    # người ở cuối danh sách được dời vào chỗ của người vừa ra, và người sang khu khác, nên vài người lệch thứ tự: ghép lại riêng nhóm đó, chung mọi khu
    odd, free = np.flatnonzero(picked < 0), np.setdiff1d(np.arange(len(old)), picked)
    if len(odd):
        rows, cols = _cheapest(new[odd], old[free], gone[free])
        picked[odd[rows]] = free[cols]
    return picked


def _cheapest(new: np.ndarray, old: np.ndarray, gone: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Ghép sao cho tổng quãng đường nhỏ nhất. Chỉ xét người ở gần, vì xét mọi cặp thì một lượt cả khán đài mất nhiều phút.
    Có người không ghép được với ai ở gần thì mới xét hết."""
    near = cKDTree(new[:, :2]).sparse_distance_matrix(cKDTree(old[:, :2]), NEAR, output_type="coo_matrix")
    price = near.data + OTHER * (new[near.row, 2] != old[near.col, 2]) - gone[near.col]
    # cộng thêm CAP + 1 cho mọi cặp để giá luôn dương, không đổi cách ghép rẻ nhất. Đổi ra số nguyên (phần triệu mét) vì số lẻ làm scipy có lúc chạy mãi
    price = np.round((price + CAP + 1) * 1e6)
    try:
        return min_weight_full_bipartite_matching(csr_matrix((price, (near.row, near.col)), near.shape))
    except ValueError:
        a, b = new[:, None], old[None]
        return linear_sum_assignment(np.hypot(a[..., 0] - b[..., 0], a[..., 1] - b[..., 1]) + OTHER * (a[..., 2] != b[..., 2]) - gone)


def _in_order(old: np.ndarray, new: np.ndarray) -> np.ndarray:
    """Ghép mà giữ nguyên thứ tự hai danh sách, tổng quãng đường nhỏ nhất."""
    n, drop = len(new), len(old) - len(new)
    best, turns = np.concatenate([[0.0], np.cumsum(_cost(old[:n], new))]), []  # best[j]: đã ghép j người mới và bỏ k người cũ
    for k in range(1, drop + 1):
        step = np.concatenate([[0.0], np.cumsum(_cost(old[k:k + n], new))])
        switch = best - step  # bỏ người old[j + k - 1] ngay trước người mới thứ j
        low = np.minimum.accumulate(switch)
        turns.append(np.maximum.accumulate(np.where(switch == low, np.arange(n + 1), 0)))
        best = low + step
    shift, j = np.zeros(n, int), n
    for k in range(drop, 0, -1):
        j = turns[k - 1][j]
        shift[j:] += 1
    return np.arange(n) + shift


def _cost(a, b):
    return np.hypot(a[:, 0] - b[:, 0], a[:, 1] - b[:, 1]) + OTHER * (a[:, 2] != b[:, 2])


def _own_door(far: np.ndarray, names: list[str], who: list) -> np.ndarray:
    """Cửa của khoang xe lăn nằm chồng lên một cửa thường, nên nhìn chỗ đứng không biết là cửa nào. Chỉ người đi xe lăn dùng cửa của khoang.
    far: khoảng cách từ mỗi cửa (hàng) tới mỗi người (cột)."""
    chair = np.array([bool(p.than) for p in who])
    bay = np.isin(names, [p.khu for p in who if p.than])  # khối ghế xe lăn và cửa của nó cùng tên
    return far + np.where(np.outer(bay, ~chair), np.inf, np.where(np.outer(bay, chair), -0.01, 0.0))


def read(film: Path, place: Place, remaining: int) -> list[dict]:
    """Mỗi người: area, zone (khối ghế), group, exit (None nếu không ra được), out (giây cuối còn thấy), late (giây được báo chậm hơn đợt đầu).
    remaining: số người không ra được của lượt đó, đã ghi trong summary.
    Không dùng để đếm cặp bị tách: đọc lẫn hai người đứng sát nhau là ra một cặp tách giả. Số đó lấy ở runs/people.py."""
    with gzip.open(film, "rt", encoding="utf-8") as f:
        saved = json.load(f)
    codes, fps = list(saved["areas"]), saved["fps"]
    parts = {c: Part(c, None, *place.ve["dat"][c]) for c in codes}
    doors = {d: shapely.Polygon(v.vung) for d, v in place.dich.items() if d not in place.chan}

    def frame(code, i):
        rows = np.array([[*parts[code].at(p), p[3] if len(p) > 3 else -1] for p in saved["areas"][code][i]], float)
        return rows.reshape(-1, 3)

    who = place.nguoi
    now = np.array([[*p.cho, GROUPS.index("wheelchair" if p.than else p.nhom) if p.than or p.nhom in GROUPS else -1] for p in who], float)
    where = np.array([codes.index(p.khu.split("-")[0]) for p in who])
    alive, out, count = np.ones(len(who), bool), np.zeros(len(who)), len(saved["areas"][codes[0]])
    speed = np.zeros_like(now)  # mét đi được giữa hai khung, để đoán chỗ kế tiếp
    for i in range(count):
        each = [frame(c, i) for c in codes]
        seen, at, pool = np.concatenate(each), np.repeat(np.arange(len(codes)), [len(e) for e in each]), np.flatnonzero(alive)
        spots = shapely.points(now[pool, 0], now[pool, 1])
        to_door = np.min([shapely.distance(d, spots) for d in doors.values()], axis=0)
        # biến mất thì phải ở gần cửa
        picked = pool[_match(now[pool] + speed[pool], seen, np.minimum(STEEP * np.maximum(to_door - REACH, 0), CAP), where[pool], at)]
        found, moved, home = np.zeros(len(who), bool), now.copy(), where.copy()
        moved[picked], home[picked], found[picked] = seen, at, True
        speed[found, :2] = moved[found, :2] - now[found, :2]
        alive, now, where = found, moved, home
        out[alive] = i / fps
    names, last = list(doors), shapely.points(now[:, 0], now[:, 1])
    far = _own_door(np.array([shapely.distance(d, last) for d in doors.values()]), names, who)
    # ai còn ở khung cuối, rồi tới ai biến mất ở xa cửa nhất, là người không ra được
    nearest, left = np.argmin(far, axis=0), np.ones(len(who), bool)
    left[np.argsort(-(far.min(axis=0) + 1000 * alive), kind="stable")[:remaining]] = False
    return [{"area": p.khu.split("-")[0], "zone": p.khu, "group": "wheelchair" if p.than else p.nhom, "exit": names[nearest[i]] if left[i] else None,
             "out": round(float(out[i]), 1), "late": p.tre} for i, p in enumerate(who)]

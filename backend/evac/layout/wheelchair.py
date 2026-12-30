"""Khoang xe lăn: một mặt phẳng thay cho vài hàng ghế sát lối ra, có lối phẳng riêng ra hành lang.

Mỗi người dùng xe lăn và người đi cùng được tính là một khối đi cùng tốc độ, vì người đi cùng đẩy xe hoặc
đi sát bên. Vì vậy không dùng kết quả ở đây để nói về cặp bị tách. Nhân viên cho từng xe vào lối, cách
nhau vài giây, ai tới trước vào trước.

Mô tả một khoang (mét, cùng trục với khán đài):
    {"left", "right": hai mép, "rear": mép sau, "depth": chiều sâu, "lane": mép trái lối phẳng, "lane_width",
     "wall": tung độ lối phẳng gặp hành lang, "places": số chỗ, "door": lối ra mà khoang này đi cùng vạch}

Nhận: Stand, mô tả khoang, các lối mở. Trả: Stand đã có khoang, Place đã thêm các khối xe lăn, số xe phải chờ nhân viên."""
import math
from dataclasses import replace

import numpy as np
from shapely import Polygon, box, unary_union

from ..audience import PARAMS
from .place import Dich, Diem, Doan, Nguoi, Place, PlaceError, ring
from .stand import Stand

RADIUS = 0.15  # người đi cùng, bằng core.RADIUS
CHAIR, MATE = 0.9, 0.5  # mét bề ngang một chỗ, giả định
BACK_OFF = 0.75  # mét trống sau hàng xe để đi dọc về miệng lối phẳng, giả định
FRONT = 0.8  # mét từ tâm xe tới mép trước khoang
EDGE = 0.2  # mét, ghế sát vách khoang hơn mức này thì bỏ vì người ngồi không đứng dậy được
RAIL = 0.02  # lan can: khán giả ở lối bậc không đi tắt qua khoang
TURN = 0.7  # tới gần chừng này thì tính là đã qua điểm rẽ; thân xe to nên phải rộng
GOAL = 2.0  # mét, đích sâu hơn của người đi bộ vì thân xe to
BODY = math.sqrt((PARAMS["xe_lan"]["dien_tich"] + math.pi * RADIUS ** 2) / math.pi)


def seats_left(seats, bays) -> list[int]:
    """Số thứ tự các ghế còn lại sau khi nhường chỗ cho khoang xe lăn."""
    return [i for i, (x, y) in enumerate(seats)
            if not any(b["left"] - EDGE < x < b["right"] + EDGE and y < b["rear"] + b["depth"] + 0.25 for b in bays)]


def with_bays(stand: Stand, bays: list[dict]) -> Stand:
    if not stand.tunnels or stand.wells:
        raise ValueError("Khoang xe lăn hiện chỉ đặt được ở khán đài có hầm riêng từng lối bậc")
    for i, b in enumerate(bays, 1):
        if b["door"] not in stand.exits:
            raise ValueError(f"Khoang xe lăn {i} gắn với lối ra không có trong mặt bằng")
        door = stand.exits[b["door"]].bounds
        if door[2] - door[0] < 2 * BODY + 0.1:
            raise ValueError(f"Lối ra {b['door']} hẹp quá, xe lăn và người đi cùng không qua được")
        if b["places"] * (CHAIR + MATE) + 0.06 > b["right"] - b["left"] + 1e-6 or b["depth"] < FRONT + BACK_OFF + BODY:
            raise ValueError(f"Khoang xe lăn {i} không đủ chỗ cho {b['places']} xe")
        if b["lane_width"] < 2 * BODY or not b["left"] <= b["lane"] <= b["right"] - b["lane_width"]:
            raise ValueError(f"Lối phẳng của khoang xe lăn {i} quá hẹp hoặc nằm ngoài khoang")
        if any(b["left"] < a.bounds[2] and a.bounds[0] < b["right"] for a in stand.aisles):
            raise ValueError(f"Khoang xe lăn {i} đè lên lối bậc")
    order = sorted(bays, key=lambda b: b["left"])
    if any(a["right"] > b["left"] for a, b in zip(order, order[1:])):
        raise ValueError("Hai khoang xe lăn chồng nhau")
    area = stand.walkable
    for b in bays:
        front = b["rear"] + b["depth"]
        area = area.difference(box(b["left"], -0.01, b["right"], front + 0.37))
        area = unary_union([area, box(b["left"] + RAIL, b["rear"], b["right"] - RAIL, front),
                            box(b["lane"], b["wall"] - 0.05, b["lane"] + b["lane_width"], b["rear"]), _goal(stand, b)])
    if not isinstance(area, Polygon):
        raise ValueError("Khoang xe lăn không nối được với hành lang")
    return replace(stand, walkable=area, seats=[stand.seats[i] for i in seats_left(stand.seats, bays)], bays=tuple(bays))


def _goal(stand: Stand, bay: dict) -> Polygon:
    left, _, right, line = stand.exits[bay["door"]].bounds
    return box(left, line - GOAL, right, line)


def pairs(bay: dict, params: dict, rng, slow: float | None = None) -> list[tuple[float, float, float]]:
    """(hoành độ, tốc độ, giây khởi hành) của từng khối. slow: mọi khối đi đúng tốc độ này, để thử trường hợp xấu."""
    low, high = params["toc_do_trong_khoang"]
    wait, middle, out = params["phan_ung"], bay["lane"] + bay["lane_width"] / 2, []
    for i in range(bay["places"]):
        x = bay["left"] + 0.06 + i * (CHAIR + MATE) + CHAIR / 2
        speed = slow or float(min(np.clip(rng.normal(*params["xe_lan"]["toc_do"]), low, high),
                                  np.clip(rng.normal(*params["nhom"]["adult"]["toc_do"]), low, high)))
        start = float(np.clip(rng.lognormal(math.log(wait["trung_vi"]), wait["do_lech"], 2), *wait["khoang"]).max())
        out.append([x, speed, start])
    arrive = [start + (bay["depth"] - FRONT - BACK_OFF + abs(x - middle)) / speed for x, speed, start in out]
    last = -math.inf
    for i in sorted(range(len(out)), key=arrive.__getitem__):  # tới quá sát xe trước thì đợi thêm tại chỗ
        more = max(0.0, last + params["xe_lan"]["gian_cach"] - arrive[i])
        last = arrive[i] + more
        out[i][2] += more
    return [tuple(v) for v in out]


def rng_for(seed: int, bay: int):
    return np.random.default_rng([seed, 1000 + bay])


def places(stand: Stand) -> int:
    return sum(b["places"] for b in stand.bays)


def filled(stand: Stand, count: int | None = None) -> list[dict]:
    """Các khoang, "places" là số xe có mặt. count: tổng số xe, bỏ trống thì đầy khoang.
    Vé không ghi xe nào ở khoang nào nên xếp đầy khoang trước rồi mới sang khoang sau, đây là giả định."""
    if count is None:
        return list(stand.bays)
    if not 0 <= count <= places(stand):
        raise PlaceError(f"Có {count} xe lăn nhưng các khoang chỉ có {places(stand)} chỗ")
    out = []
    for b in stand.bays:
        here = min(count, b["places"])
        out.append(b | {"places": here})
        count -= here
    return out


def waiting(stand: Stand, open_exits, count: int | None = None) -> int:
    """Số xe lăn phải chờ nhân viên tại khoang vì lối không bậc của khoang bị đóng."""
    return sum(b["places"] for b in filled(stand, count) if b["door"] not in open_exits)


def add_chairs(place: Place, stand: Stand, seed: int, slow: float | None = None, count: int | None = None) -> Place:
    """Thêm các khối xe lăn vào nơi sơ tán đã có khán giả. Khoang có lối ra bị đóng thì không thêm, xem waiting().
    count: số xe có mặt, bỏ trống thì đầy khoang."""
    if place.nguoi and place.nguoi[0].nhom is None:
        raise PlaceError("Khoang xe lăn cần danh sách khán giả có chia nhóm")
    points, parts, goals, people = dict(place.diem), dict(place.doan), dict(place.dich), []
    params = place.thong_so
    for n, b in enumerate(filled(stand, count), 1):
        if b["door"] in place.chan or not b["places"]:
            continue
        name, rear, middle = f"xe-lan-{n}", b["rear"], b["lane"] + b["lane_width"] / 2
        left, _, right, line = stand.exits[b["door"]].bounds
        side = min(0.8, (right - left) / 2)
        points |= {f"{name}-dau": Diem((b["right"] - 0.5, rear + 1), 0.0), f"{name}-mieng": Diem((middle, rear + 0.55), TURN),
                   f"{name}-cuoi": Diem((middle, b["wall"]), TURN),
                   f"{name}-cua": Diem((min(max(middle, left + side), right - side), line + 1.4), TURN)}
        parts |= {
            f"{name}-san": Doan(f"{name}-dau", f"{name}-mieng", b["depth"], "phang", ring(box(b["left"], rear, b["right"], rear + BACK_OFF + 0.25))["ngoai"]),
            f"{name}-loi": Doan(f"{name}-mieng", f"{name}-cuoi", b["lane_width"], "phang", ring(box(b["lane"], b["wall"], b["lane"] + b["lane_width"], rear))["ngoai"]),
            f"{name}-sanh": Doan(f"{name}-cuoi", f"{name}-cua", 3.0, "phang")}
        goals[name] = Dich(f"{name}-cua", ring(_goal(stand, b))["ngoai"])
        people += [Nguoi((x + 0.04, rear + b["depth"] - FRONT), (x + 0.04, rear + BACK_OFF), name, [f"{name}-san", f"{name}-loi", f"{name}-sanh"],
                         name, "wheelchair", than=BODY, toc_do=speed, khoi_hanh=start)
                   for x, speed, start in pairs(b, params, rng_for(seed, n), slow)]
    groups = params["nhom"] | {"wheelchair": {"toc_do": tuple(params["xe_lan"]["toc_do"])}}
    return replace(place, diem=points, doan=parts, dich=goals, nguoi=[*place.nguoi, *people], thong_so=params | {"nhom": groups})

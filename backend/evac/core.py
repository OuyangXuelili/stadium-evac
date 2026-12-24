"""Lõi mô phỏng chung: đọc một nơi ở định dạng chung (place.py), cho mọi người đi ra, ghi quỹ đạo.

Không có chỗ nào ở đây hỏi nơi đó là khán đài hay khu đô thị. Bộ mô phỏng từng người nằm ở engine.py.

Nhận: một Place, một seed. Trả: file quỹ đạo và ghi chú của lượt."""
import json
import math
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import numpy as np
from shapely import Point, Polygon

from .engine import PUSH, Crowd, overlaps
from .place import Place, check, length

# Chỉnh theo thí nghiệm 300 người ở ESPRIT arena (validate.py). Lưu lượng qua lối hẹp cao
# hơn mức thiết kế tối đa của Green Guide, vì thí nghiệm thật cũng cao hơn mức đó.
RADIUS = 0.15
# Mặc định của JuPedSim là 5: góc tường đẩy người ngược lại, hàng ghế bị kẹt cứng.
WALL_PUSH = 1.0
TIME_GAP = 0.8
DT = 0.05
FRAME_TIME = 0.2  # giây giữa hai khung hình được ghi; đông người thì ghi thưa gấp đôi
CROWD = 600
PAIR_GAP = 2.0  # mét: người đi trước chờ khi cách người đi cùng xa hơn mức này. Gần nhất có Huang 2018, dẫn trong arXiv 2107.13293 trang 23:
# phần sau của nhóm đuổi theo khi cách quá khoảng 2 m. Đo lúc đi bộ thường, không phải lúc sơ tán
PAIR_WAIT = 0.3  # lúc chờ thì đi bằng 30% tốc độ, không dừng hẳn để khỏi chắn lối
PAIR_MOUTH = 1.2  # mét, giả định: người kia còn trong hàng ghế thì đợi ngay ở miệng hàng, không nép
PAIR_FAR = 3.5  # mét, giả định: xa hơn mức này thì đứng lại hẳn, miễn là người kia đang tiến tới
PAIR_IDLE = 30.0  # giây, giả định: người kia đứng yên quá mức này thì lại nhích lên, để không ai chặn đường của ai mãi
PAIR_CLING = 0.8  # mét, giả định: cách xa hơn mức này thì người đi sau nép người lách theo, để không bị chen vào giữa
PAIR_REACH = 1.1  # mét tính từ giữa lối, giả định: chỉ nép khi đã tới miệng hàng ghế hoặc đang trên lối
PAIR_CLEAR = 1.0  # mét, giả định: có người ngay sau lưng trong khoảng này thì không đứng đợi, chỉ đi chậm
# Hai người đứng hai bên miệng hàng ghế có thể nhường nhau mãi, khóa cả lối bậc dù phía trước trống.
# Người thật sẽ xoay vai lách qua: ai đứng yên quá lâu mà phía trước không còn ai thì thu người lại
# và đi thẳng tới đích, ít bị người bên cạnh đẩy lệch, cho tới khi đi được một đoạn. Người đứng giữa
# đám đông thì không, vì sẽ bị đẩy qua lưng ghế.
# Các số là giả định.
JAM_TIME = 10.0  # giây
JAM_MOVE = 0.1  # mét, đi ít hơn mức này coi là đứng yên
SLIM_RADIUS = 0.12
AHEAD = 1.0  # mét, tầm nhìn để biết phía trước còn ai
SLIM_PUSH = 2.0  # lực đẩy giữa người với người lúc lách, bình thường là PUSH
SLIM_MOVE = 0.4  # mét, đi được chừng này thì trở lại bình thường
CONTROL_TIME = 0.25  # giây giữa hai lần cập nhật tốc độ, lối đi
REROUTE_EVERY = 2.0  # giây giữa hai lần xem xét đổi cửa
# JuPedSim dò người trong 3 m và tường trong 4 m, ghi cứng trong mã nguồn, tốn gần hết thời gian.
# Mô hình chỉ cần nhìn xa bằng tốc độ * TIME_GAP + thân người (tối đa 1,9 m). Phóng to mọi độ dài
# cùng một tỷ lệ thì công thức đi bộ không đổi, còn tầm dò rút lại: 3 / 1,5 = 2 m.
SIGHT = 3.0
SCALE = 1.5


@dataclass(frozen=True)
class Result:
    evacuated: int
    remaining: int
    total_time: float
    switched: int  # số người đã đổi cửa ít nhất một lần
    mean_reaction: float  # giay


def run(place: Place, out: Path, rng: np.random.Generator, limit: float = 900, radius: float = RADIUS,
        time_gap: float = TIME_GAP, react: bool = True, stall: float = 90,
        wall: float = WALL_PUSH, dt: float = DT, scale: float = SCALE,
        jam: float = JAM_TIME,
        change_goal: Callable[[dict, np.random.Generator], dict[int, str]] | None = None,
        on_progress: Callable[[float, int], None] | None = None, incident=None) -> Result:
    """incident: vật rơi chặn lối giữa chừng (incident.py): có at, area và gọi được để hỏi ai phải đi vòng.
    change_goal: hàm nhận {người: (chỗ đứng, đích)} và trả về ai nên đổi sang đích nào; bỏ trống thì không ai đổi.
    jam: đứng yên đầu hàng chừng này giây thì được lách.
    stall: chừng này giây không có ai ra thêm thì coi là kẹt và dừng.
    scale: 1 = không phóng to, chỉ dùng để đối chiếu."""
    check(place)
    who, params = place.nguoi, place.thong_so
    low, high = params["toc_do_trong_khoang"]
    out.unlink(missing_ok=True)
    frame_time = FRAME_TIME * (2 if len(who) > CROWD else 1)
    k = min(scale, SIGHT / (high * time_gap + 2 * radius)) if scale > 1 else 1
    # giữ dải lưng ghế: bỏ đi thì nhanh hơn nhưng người tràn sang hàng khác
    crowd = Crowd(place.area, dt, k, out, every=round(frame_time / dt))

    # Đi thẳng tới điểm vào của đoạn đầu tiên trước (với khán đài là giữa lối đi), rồi mới theo đường.
    # Nếu nhắm cửa ngay từ ghế thì mọi người chen vào góc hàng ghế và kẹt lại ở đó.
    @cache
    def entry(x, y):
        return crowd.point_route(x, y, 0.1)

    @cache
    def through(via, goal):
        return crowd.exit_route(Polygon(place.dich[goal].vung), via)

    def onward(route, goal):
        """Đi qua cuối từng đoạn rồi vào đích."""
        ends = (place.diem[place.doan[s].den] for s in route)
        return through(tuple((*e.toa_do, e.ban_kinh) for e in ends if e.ban_kinh), goal)

    goals = [g for g in place.dich if g not in place.chan]
    for goal in goals:
        for route in sorted({tuple(p.duong) for p in who if change_goal or p.dich == goal}):
            onward(route, goal)

    mean, spread, *span = params["toc_do_chung"]
    speeds = np.clip(rng.normal(mean, spread, len(who)), *span)
    wait = params["phan_ung"]
    reactions = np.clip(rng.lognormal(np.log(wait["trung_vi"]), wait["do_lech"], len(who)), *wait["khoang"])
    if not react:  # thí nghiệm: mọi người đi ngay khi có hiệu lệnh
        reactions[:] = 0
    pairs = [(i, p.di_cung) for i, p in enumerate(who) if p.di_cung is not None and i < p.di_cung]
    if who[0].nhom is not None:
        groups = params["nhom"]
        means, spreads = np.array([groups[p.nhom]["toc_do"] for p in who]).T
        speeds = np.clip(rng.normal(means, spreads), low, high)
        for i, p in enumerate(who):
            if react and "nhan_tre" in groups[p.nhom]:
                reactions[i] += rng.uniform(*groups[p.nhom]["nhan_tre"])
        for i, j in pairs:  # cùng đi một lúc, theo người chậm hơn
            speeds[i] = speeds[j] = min(speeds[i], speeds[j])
            reactions[i] = reactions[j] = max(reactions[i], reactions[j])
    reactions = reactions + [p.tre for p in who]
    for i, p in enumerate(who):
        speeds[i] = speeds[i] if p.toc_do is None else p.toc_do
        reactions[i] = reactions[i] if p.khoi_hanh is None else p.khoi_hanh

    base, target, seated, path, wide, ids = {}, {}, {}, {}, {}, []  # wide: thân to, không thu nhỏ được khi lách
    for p, speed, reaction in zip(who, speeds, reactions):
        a = crowd.add(*p.cho, entry(*p.vao), p.than or radius, time_gap, wall)
        if p.than:
            wide[a] = p.than
        base[a], target[a], path[a] = float(speed), p.dich, tuple(p.duong)
        ids.append(a)
        seated[a] = float(reaction)
    notes = {"reaction": dict(seated), "speed": dict(base), "group": {a: p.nhom for a, p in zip(ids, who) if p.nhom is not None},
             "pairs": [(ids[i], ids[j]) for i, j in pairs]}
    aside = set()  # đang nép vào để đợi
    moved = {}  # {người có cặp: (chỗ đứng, lần cuối nhích được là lúc nào)}
    holding, slow = {}, {}  # holding: {người: đi bằng mấy phần tốc độ để chờ người đi cùng}
    step = dict.fromkeys(ids, 0)  # đang ở đoạn thứ mấy trên đường của mình

    # Trục của từng đoạn, để biết ai đi trước ai: còn bao xa dọc trục tới cuối đoạn
    axis = {}
    for name, s in place.doan.items():
        (x0, y0), (x1, y1) = place.diem[s.tu].toa_do, place.diem[s.den].toa_do
        far = math.hypot(x0 - x1, y0 - y1)
        axis[name] = x1, y1, (x0 - x1) / far, (y0 - y1) / far

    @cache
    def after(route, i):
        return sum(length(place, s) for s in route[i + 1:])

    def pace(a):
        crowd.set_speed(a, base[a], slow.get(a, 1), holding.get(a, 1))

    def squeeze(a, thin):
        """Thu người lại để lách, hoặc trở về bình thường."""
        crowd.set_body(a, wide.get(a) or (min(radius, SLIM_RADIUS) if thin else radius), SLIM_PUSH if thin else PUSH)

    def along(a, position):
        """(còn bao xa dọc trục, lệch trục bao nhiêu) so với đoạn đang đi."""
        x, y, ux, uy = axis[path[a][step[a]]]
        dx, dy = position[0] - x, position[1] - y
        return dx * ux + dy * uy, abs(dx * uy - dy * ux)

    def togo(a, position):  # còn bao xa, để biết ai đang đi trước
        rest, aside = along(a, position)
        while a not in entering and step[a] < len(path[a]) - 1 and rest <= place.diem[place.doan[path[a][step[a]]].den].ban_kinh:
            step[a] += 1
            rest, aside = along(a, position)
        return rest + (aside if a in entering else 0) + after(path[a], step[a])

    def leads(a):  # không còn ai cùng đoạn ở ngay phía trước
        mine = togo(a, crowd.place(a))
        given_up = {b for b in slim if crowd.time - still[b][1] >= jam}  # đã lách mà vẫn vướng: tới lượt người kế bên lách
        return not any(b != a and b not in seated and b not in given_up and path[b][step[b]] == path[a][step[a]] and togo(b, crowd.place(b)) < mine
                       for b in crowd.near(a, AHEAD))

    def blocks(a, mate):  # đứng lại ở đây thì chắn người ngay phía sau
        mine = togo(a, crowd.place(a))
        return any(b not in (a, mate) and b not in seated and path[b][step[b]] == path[a][step[a]] and togo(b, crowd.place(b)) > mine
                   for b in crowd.near(a, PAIR_CLEAR))

    # Tốc độ trên bậc so với đường phẳng: theo nhóm và chiều đi nếu có số đo, không thì theo hệ số chung
    factor = {n: s.huong for n, s in place.doan.items() if s.loai == "bac"}
    kind = {a: p.nhom for a, p in zip(ids, who)}

    @cache
    def on_steps(group, way):
        g = params["nhom"].get(group) or {}
        return g["toc_do_bac"][way] / g["toc_do"][0] if way and "toc_do_bac" in g else params["he_so_tren_bac"]

    first = {p.duong[0] for p in who} if not incident else {n for n, s in place.doan.items() if s.vung}
    zones = {n: crowd.zone(Polygon(s.vung)) for n, s in place.doan.items() if s.vung and (n in first or n in factor)}
    total, switched = len(base), set()
    entering = set(base)  # chưa vào tới đoạn đầu tiên
    next_check, next_look = REROUTE_EVERY, 0.0
    still, slim = {}, set()  # still: {người: (chỗ đứng, từ lúc nào)}
    left, last_exit = crowd.count, 0.0
    hit, cut_off, next_guide = set(), set(), incident.at if incident else math.inf  # bị vật rơi trúng; bị cô lập
    while crowd.count > len(cut_off) and crowd.time < limit:
        if crowd.time >= next_guide:
            if next_guide == incident.at:
                body = incident.area.buffer(radius)
                hit = {a for a, p in crowd.places().items() if body.covers(Point(p))}
                crowd.remove(hit)
                crowd.close_area(incident.area)
                for a in hit:
                    seated.pop(a, None)
                    slow.pop(a, None)
                    holding.pop(a, None)
                    entering.discard(a)
                rest = place.area.difference(incident.area)
                exits = [e for e in (Polygon(place.dich[d].vung) for d in goals) if not overlaps(e, incident.area)]
                ways = [g for g in getattr(rest, "geoms", [rest]) if any(g.intersects(e) for e in exits)]
                cut_off = {a for a, p in crowd.places().items() if not any(g.distance(Point(p)) < 0.02 for g in ways)}
                for a in cut_off:
                    base[a] = 0.0
                    pace(a)
                left, last_exit = crowd.count, crowd.time
            next_guide += REROUTE_EVERY
            for a, (spot, route, goal) in incident({a: (p, target[a], path[a][step[a]:]) for a, p in crowd.places().items() if a not in cut_off}, crowd.time).items():
                path[a], target[a], step[a] = tuple(route), goal, 0
                entering.add(a)
                switched.add(a)
                crowd.send(a, entry(*spot))
        if crowd.count < left:
            left, last_exit = crowd.count, crowd.time
        elif crowd.time - last_exit > stall:  # đã kẹt, chạy tiếp cũng vô ích
            break
        for a in [a for a, t in seated.items() if t <= crowd.time]:
            del seated[a]
            pace(a)
        inside = {n: crowd.inside(z) for n, z in zones.items()}
        for n in first:
            for a in inside[n] & entering:
                if path[a][0] == n:  # đi ngang qua lối khác thì chưa rẽ
                    entering.remove(a)
                    crowd.send(a, onward(path[a], target[a]))
        now = {a: on_steps(kind[a], way) for n, way in factor.items() for a in inside[n]}
        changed, slow = {a for a in now.keys() | slow.keys() if now.get(a) != slow.get(a)}, now
        if pairs:  # người đi trước chờ người đi cùng
            here = crowd.places()
            waiting, beside = {}, set()
            for i, j in pairs:
                a, b = ids[i], ids[j]
                if a not in here or b not in here:
                    continue
                gap, split = math.dist(here[a], here[b]), (a in entering) != (b in entering)  # split: một người đã vào lối
                if gap > PAIR_CLING and not (a in entering and b in entering):
                    last = (a if a in entering else b) if split else max(a, b, key=lambda one: togo(one, here[one]))
                    if along(last, here[last])[1] < PAIR_REACH:
                        beside.add(last)
                if gap > (PAIR_MOUTH if split else PAIR_GAP):
                    ahead = min(a, b, key=lambda one: togo(one, here[one]))
                    if split:
                        ahead = b if a in entering else a
                    behind = b if ahead == a else a
                    if blocks(ahead, behind):  # có người ngay sau lưng: không đứng lại, nhưng đi chậm và nép để người đi cùng đuổi kịp
                        waiting[ahead] = PAIR_WAIT
                        beside.add(ahead)
                        continue
                    spot, since = moved.get(behind, (None, 0.0))
                    if spot is None or math.dist(here[behind], spot) > JAM_MOVE:
                        moved[behind] = here[behind], crowd.time
                        since = crowd.time
                    coming = crowd.time - since < PAIR_IDLE
                    waiting[ahead] = 0.0 if coming and (split or gap > PAIR_FAR) else PAIR_WAIT
                    if gap > PAIR_FAR and waiting[ahead] == 0:
                        beside.add(ahead)
            turned = {a for a in waiting.keys() | holding.keys() if waiting.get(a) != holding.get(a)} & here.keys()
            for a in (beside ^ aside) & here.keys() - slim:  # đứng đợi thì nép vào cho người khác đi qua
                squeeze(a, a in beside)
            aside = beside
            changed |= turned
            holding = waiting
        for a in changed:
            if a not in seated:
                pace(a)

        if crowd.time >= next_look:
            next_look += 1
            for a, here_now in crowd.places().items():
                if a in seated:
                    continue
                spot, since = still.get(a, (None, 0))
                if spot is None or math.dist(here_now, spot) > (SLIM_MOVE if a in slim else JAM_MOVE):
                    still[a] = here_now, crowd.time
                    if a in slim:
                        slim.remove(a)
                        if a not in aside:
                            squeeze(a, False)
                elif a not in slim and crowd.time - since >= jam and leads(a):
                    slim.add(a)
                    still[a] = here_now, crowd.time
                    squeeze(a, True)

        if change_goal and crowd.time >= next_check:
            next_check += REROUTE_EVERY
            for a, goal in change_goal({a: (p, target[a]) for a, p in crowd.places().items()}, rng).items():
                crowd.send(a, onward(path[a], goal))
                target[a] = goal
                switched.add(a)
        if on_progress:
            on_progress(crowd.time, crowd.count)
        crowd.step(round(CONTROL_TIME / dt))
    crowd.close()
    notes["stuck"] = [*crowd.places(), *hit]
    if incident:
        notes["hit"] = sorted(hit)  # đã nằm trong stuck, ghi riêng để không lẫn với chỗ ùn
        notes["incident"] = incident.report() | {"hit": len(hit), "cut_off": len(cut_off), "rerouted": len(switched)}
    notes["goal"] = target
    notes["switched"] = sorted(switched)
    notes["zone"] = {a: p.khu for a, p in zip(ids, who)}
    out.with_suffix(".json").write_text(json.dumps(notes))
    return Result(total - crowd.count - len(hit), crowd.count + len(hit), crowd.time, len(switched), float(reactions.mean()))

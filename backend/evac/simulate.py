"""Chạy một phương án sơ tán bằng JuPedSim, ghi quỹ đạo ra file sqlite."""
import json
import math
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import jupedsim as jps
import numpy as np
import shapely
from shapely import affinity

from .audience import NOTICE_DELAY, SPEED_RANGE, Person, draw_speeds
from .rerouting import choose_doors
from .stand import Stand
from .zones import door_widths, usual_exit, zone_of

WALK_SPEED = 1.2  # m/s trên mặt phẳng
STAIR_FACTOR = 0.5  # giả định: trên cầu thang đi bằng nửa tốc độ
# Chỉnh theo thí nghiệm 300 người ở ESPRIT arena (validate.py). Lưu lượng qua lối hẹp cao
# hơn mức thiết kế tối đa của Green Guide, vì thí nghiệm thật cũng cao hơn mức đó.
RADIUS = 0.15
# Mặc định của JuPedSim là 5: góc tường đẩy người ngược lại, hàng ghế bị kẹt cứng.
WALL_PUSH = 1.0
TIME_GAP = 0.8
# Thời gian phản ứng trước khi đứng dậy: trung vị 26 s, 90% trước 57 s, trong khoảng 5-70 s
# (Aucoin, FEMTC 2018, số liệu một sân vận động; cần đọc kỹ nguồn trước khi trích dẫn)
REACTION_MEDIAN, REACTION_SIGMA, REACTION_RANGE = 26.0, 0.61, (5.0, 70.0)
DT = 0.05
FRAME_TIME = 0.2  # giây giữa hai khung hình được ghi; đông người thì ghi thưa gấp đôi
CROWD = 600
PAIR_GAP = 2.0  # mét, giả định: người đi trước chờ khi cách người đi cùng xa hơn mức này
PAIR_WAIT = 0.3  # lúc chờ thì đi bằng 30% tốc độ, không dừng hẳn để khỏi chắn lối
# Hai người đứng hai bên miệng hàng ghế có thể nhường nhau mãi, khóa cả lối bậc dù phía trước trống.
# Người thật sẽ xoay vai lách qua: ai đứng yên quá lâu mà phía trước không còn ai thì thu người lại
# và đi thẳng tới đích, ít bị người bên cạnh đẩy lệch, cho tới khi đi được một đoạn. Người đứng giữa
# đám đông thì không, vì sẽ bị đẩy qua lưng ghế.
# Các số là giả định.
JAM_TIME = 10.0  # giây
JAM_MOVE = 0.1  # mét, đi ít hơn mức này coi là đứng yên
SLIM_RADIUS = 0.12
AHEAD = 1.0  # mét, tầm nhìn để biết phía trước còn ai
PUSH, SLIM_PUSH = 8.0, 2.0  # lực đẩy giữa người với người: mặc định của JuPedSim và lúc lách
SLIM_MOVE = 0.4  # mét, đi được chừng này thì trở lại bình thường
CONTROL_TIME = 0.25  # giây giữa hai lần cập nhật tốc độ, lối đi
REROUTE_EVERY = 2.0  # giây giữa hai lần xem xét đổi cửa
# JuPedSim dò người trong 3 m và tường trong 4 m, ghi cứng trong mã nguồn, tốn gần hết thời gian.
# Mô hình chỉ cần nhìn xa bằng tốc độ * TIME_GAP + thân người (tối đa 1,9 m). Phóng to mọi độ dài
# cùng một tỷ lệ thì công thức đi bộ không đổi, còn tầm dò rút lại: 3 / 1,5 = 2 m.
SIGHT = 3.0
SCALE = 1.5
NEIGHBOR_RANGE, WALL_RANGE = 0.1, 0.02  # mét, mặc định của JuPedSim


@dataclass(frozen=True)
class Result:
    evacuated: int
    remaining: int
    total_time: float
    switched: int  # số người đã đổi cửa ít nhất một lần
    mean_reaction: float  # giay


def enlarge(shape, k: float):
    return shapely.set_precision(affinity.scale(shape, k, k, origin=(0, 0)), 1e-6)


class Writer(jps.SqliteTrajectoryWriter):
    """Ghi quỹ đạo theo mét thật, dù mô phỏng chạy trên mặt bằng phóng to."""

    def __init__(self, stand: Stand, scale: float, **options):
        super().__init__(**options)
        self.scale, self.floor = scale, SimpleNamespace(as_wkt=lambda wkt=stand.walkable.wkt: wkt)

    def real(self, sim):
        return SimpleNamespace(
            delta_time=sim.delta_time, iteration_count=sim.iteration_count, get_geometry=lambda: self.floor,
            agents=lambda: (SimpleNamespace(
                id=a.id, position=(a.position[0] / self.scale, a.position[1] / self.scale),
                orientation=a.orientation) for a in sim.agents()))

    def begin_writing(self, simulation):
        super().begin_writing(self.real(simulation))

    def write_iteration_state(self, simulation):
        if simulation.iteration_count() % self.every_nth_frame() == 0:
            super().write_iteration_state(self.real(simulation))


def run(stand: Stand, open_exits: list[str], out: Path, reroute: bool = False,
        seed: int = 1, limit: float = 900, radius: float = RADIUS,
        time_gap: float = TIME_GAP, react: bool = True, stall: float = 90,
        wall: float = WALL_PUSH, dt: float = DT, plan: dict[str, str] | None = None,
        people: int | None = None, audience: list[Person] | None = None,
        scale: float = SCALE,
        on_progress: Callable[[float, int], None] | None = None) -> Result:
    """plan: {khu: cửa} theo phiếu phân luồng; khu không có trong phiếu đi cửa gần nhất.
    people: số khán giả, chọn ngẫu nhiên trong các ghế; bỏ trống = kín ghế.
    audience: danh sách khán giả có nhóm và người đi cùng, thay cho people.
    scale: 1 = không phóng to, chỉ dùng để đối chiếu."""
    if unknown := set((plan or {}).values()) - set(open_exits):
        raise ValueError(f"Phieu phan luong dung cua khong mo: {sorted(unknown)}")
    rng = np.random.default_rng(seed)
    seats = stand.seats
    if audience is not None:
        if reroute and stand.tunnels:
            raise ValueError("Khán đài có hầm riêng không đổi cửa được sau khi vào lối bậc")
        seats = [seats[p.seat] for p in audience]
    elif people is not None and people < len(seats):
        seats = [seats[i] for i in sorted(rng.choice(len(seats), people, replace=False))]
    out.unlink(missing_ok=True)
    frame_time = FRAME_TIME * (2 if len(seats) > CROWD else 1)
    k = min(scale, SIGHT / (SPEED_RANGE[1] * time_gap + 2 * radius)) if scale > 1 else 1
    writer = Writer(stand, k, output_file=out, every_nth_frame=round(frame_time / dt))
    sim = jps.Simulation(
        model=jps.CollisionFreeSpeedModelV2(),
        geometry=enlarge(stand.walkable, k),  # giữ dải lưng ghế: bỏ đi thì nhanh hơn nhưng người tràn sang hàng khác
        dt=dt,
        trajectory_writer=writer,
    )
    routes, doors = {}, {}
    for name in open_exits:
        stage = sim.add_exit_stage(enlarge(stand.exits[name], k))
        if stand.tunnels:
            # Đi qua chân lối bậc rồi mới hướng ra cửa: đường đi như cũ, nhưng JuPedSim tìm
            # đường ngắn hơn nên mỗi bước nhanh hơn nhiều.
            foot = sim.add_waypoint_stage((stand.lanes[int(name) - 1] * k, 0.2 * k), 0.8 * k)
            journey = jps.JourneyDescription([foot, stage])
            journey.set_transition_for_stage(foot, jps.Transition.create_fixed_transition(stage))
            routes[name] = (sim.add_journey(journey), foot)
        else:
            routes[name] = (sim.add_journey(jps.JourneyDescription([stage])), stage)
        doors[name] = (stand.exits[name].centroid.x, -stand.depth)

    # Đi thẳng ra giữa lối đi trước rồi mới hướng về cửa. Nếu nhắm cửa ngay từ ghế thì
    # mọi người chen vào góc hàng ghế và kẹt lại ở đó.
    row_routes = {}

    def row_route(x, y):
        if (x, y) not in row_routes:
            stage = sim.add_waypoint_stage((x * k, y * k), 0.1 * k)
            row_routes[x, y] = (sim.add_journey(jps.JourneyDescription([stage])), stage)
        return row_routes[x, y]

    speeds = np.clip(rng.normal(WALK_SPEED, 0.15, len(seats)), 0.8, 1.6)
    reactions = np.clip(
        rng.lognormal(np.log(REACTION_MEDIAN), REACTION_SIGMA, len(seats)), *REACTION_RANGE)
    if not react:  # thí nghiệm: mọi người đi ngay khi có hiệu lệnh
        reactions[:] = 0
    index = {p.seat: i for i, p in enumerate(audience or [])}
    pairs = [(i, index[p.mate]) for i, p in enumerate(audience or [])
             if p.mate in index and i < index[p.mate]]
    if audience is not None:
        speeds = draw_speeds([p.group for p in audience], rng)
        for i, p in enumerate(audience):
            if react and p.group == "assisted":
                reactions[i] += rng.uniform(*NOTICE_DELAY)
        for i, j in pairs:  # cùng đi một lúc, theo người chậm hơn
            speeds[i] = speeds[j] = min(speeds[i], speeds[j])
            reactions[i] = reactions[j] = max(reactions[i], reactions[j])
    base, target, seated, lanes, ids = {}, {}, {}, {}, []
    for (x, y), speed, reaction in zip(seats, speeds, reactions):
        nearest = (plan or {}).get(zone_of(stand, x, y)) or usual_exit(stand, x, open_exits)
        feet = stand.lanes
        lane = int(nearest) - 1 if stand.tunnels else min(range(len(feet)), key=lambda i: abs(feet[i] - x))
        foot = feet[lane]
        journey, stage = row_route(foot, y)
        agent = sim.add_agent(
            jps.CollisionFreeSpeedModelV2AgentParameters(
                position=(x * k, y * k), journey_id=journey, stage_id=stage,
                radius=radius * k, desired_speed=0.0, time_gap=time_gap,
                strength_geometry_repulsion=wall, strength_neighbor_repulsion=PUSH,
                range_neighbor_repulsion=NEIGHBOR_RANGE * k, range_geometry_repulsion=WALL_RANGE * k,
            )
        )
        base[agent], target[agent], lanes[agent] = float(speed), nearest, lane
        ids.append(agent)
        seated[agent] = float(reaction)
    notes = {"reaction": dict(seated), "group": {a: p.group for a, p in zip(ids, audience or [])},
             "pairs": [(ids[i], ids[j]) for i, j in pairs]}
    holding = set()

    def pace(a):
        sim.agent(a).model.desired_speed = (
            k * base[a] * (STAIR_FACTOR if a in on_stairs else 1) * (PAIR_WAIT if a in holding else 1))

    def place(a):  # vị trí thật, mét
        return a.position[0] / k, a.position[1] / k

    def togo(a, position):  # còn bao xa, để biết ai đang đi trước
        x, y = position
        return y + abs(x - stand.lanes[lanes[a]]) if a in in_row else y

    def leads(a, position):  # không còn ai cùng lối ở ngay phía trước
        mine = togo(a, place(sim.agent(a)))
        return not any(b != a and lanes[b] == lanes[a] and b not in seated and togo(b, place(sim.agent(b))) < mine
                       for b in sim.agents_in_range(position, AHEAD * k))

    widths = door_widths(stand)
    aisles = [enlarge(area, k) for area in stand.aisles]
    total, on_stairs, switched = len(base), set(), set()
    in_row = set(base)
    next_check, next_look = REROUTE_EVERY, 0.0
    still, slim = {}, set()  # still: {người: (chỗ đứng, từ lúc nào)}
    left, last_exit = sim.agent_count(), 0.0
    while sim.agent_count() and sim.elapsed_time() < limit:
        if sim.agent_count() < left:
            left, last_exit = sim.agent_count(), sim.elapsed_time()
        elif sim.elapsed_time() - last_exit > stall:  # đã kẹt, chạy tiếp cũng vô ích
            break
        for a in [a for a, t in seated.items() if t <= sim.elapsed_time()]:
            del seated[a]
            pace(a)
        inside = [set(sim.agents_in_polygon(area)) for area in aisles]
        now = set().union(*inside)
        for a in now & in_row:
            if a in inside[lanes[a]]:  # đi ngang qua lối bậc khác thì chưa rẽ
                in_row.remove(a)
                sim.switch_agent_journey(a, *routes[target[a]])
        changed, on_stairs = now ^ on_stairs, now
        if pairs:  # người đi trước chờ người đi cùng
            here = {a.id: place(a) for a in sim.agents()}
            waiting = set()
            for i, j in pairs:
                a, b = ids[i], ids[j]
                if a in here and b in here and math.dist(here[a], here[b]) > PAIR_GAP:
                    waiting.add(min(a, b, key=lambda k: togo(k, here[k])))
            changed |= (waiting ^ holding) & here.keys()
            holding = waiting
        for a in changed:
            if a not in seated:
                pace(a)

        if sim.elapsed_time() >= next_look:
            next_look += 1
            for agent in sim.agents():
                a, here_now = agent.id, place(agent)
                if a in seated:
                    continue
                spot, since = still.get(a, (None, 0))
                if spot is None or math.dist(here_now, spot) > (SLIM_MOVE if a in slim else JAM_MOVE):
                    still[a] = here_now, sim.elapsed_time()
                    if a in slim:
                        slim.remove(a)
                        agent.model.radius = radius * k
                        agent.model.strength_neighbor_repulsion = PUSH
                elif a not in slim and sim.elapsed_time() - since >= JAM_TIME and leads(a, agent.position):
                    slim.add(a)
                    still[a] = here_now, sim.elapsed_time()
                    agent.model.radius = min(radius, SLIM_RADIUS) * k
                    agent.model.strength_neighbor_repulsion = SLIM_PUSH

        if reroute and sim.elapsed_time() >= next_check:
            next_check += REROUTE_EVERY
            # đã bước vào lối cửa thì không quay lại nữa
            agents = {a.id: (place(a), target[a.id]) for a in sim.agents()
                      if place(a)[1] > -stand.depth}
            changes = choose_doors(
                agents, doors, widths, WALK_SPEED,
                can_switch=lambda p: p[1] <= 0, rng=rng,
            )
            for a, door in changes.items():
                sim.switch_agent_journey(a, *routes[door])
                target[a] = door
                switched.add(a)
        if on_progress:
            on_progress(sim.elapsed_time(), sim.agent_count())
        sim.iterate(round(CONTROL_TIME / dt))
    writer.close()
    notes["stuck"] = [a.id for a in sim.agents()]
    out.with_suffix(".json").write_text(json.dumps(notes))
    return Result(total - sim.agent_count(), sim.agent_count(), sim.elapsed_time(),
                  len(switched), float(reactions.mean()))

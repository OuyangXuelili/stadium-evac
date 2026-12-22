"""Chay mot phuong an so tan bang JuPedSim, ghi quy dao ra file sqlite."""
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

WALK_SPEED = 1.2  # m/s tren mat phang
STAIR_FACTOR = 0.5  # gia dinh: tren cau thang di bang nua toc do
# Chinh theo thi nghiem 300 nguoi o ESPRIT arena (validate.py). Luu luong qua loi hep cao
# hon muc thiet ke toi da cua Green Guide, vi thi nghiem that cung cao hon muc do.
RADIUS = 0.15
# Mac dinh cua JuPedSim la 5: goc tuong day nguoi nguoc lai, hang ghe bi ket cung.
WALL_PUSH = 1.0
TIME_GAP = 0.8
# Thoi gian phan ung truoc khi dung day: trung vi 26 s, 90% truoc 57 s, trong khoang 5-70 s
# (Aucoin, FEMTC 2018, so lieu mot san van dong; can doc ky nguon truoc khi trich dan)
REACTION_MEDIAN, REACTION_SIGMA, REACTION_RANGE = 26.0, 0.61, (5.0, 70.0)
DT = 0.05
FRAME_TIME = 0.2  # giay giua hai khung hinh duoc ghi; dong nguoi thi ghi thua gap doi
CROWD = 600
PAIR_GAP = 2.0  # met, gia dinh: nguoi di truoc cho khi cach nguoi di cung xa hon muc nay
PAIR_WAIT = 0.3  # luc cho thi di bang 30% toc do, khong dung han de khoi chan loi
CONTROL_TIME = 0.25  # giay giua hai lan cap nhat toc do, loi di
REROUTE_EVERY = 2.0  # giay giua hai lan xem xet doi cua
# JuPedSim do nguoi trong 3 m va tuong trong 4 m, ghi cung trong ma nguon, ton gan het thoi gian.
# Mo hinh chi can nhin xa bang toc do * TIME_GAP + than nguoi (toi da 1,9 m). Phong to moi do dai
# cung mot ty le thi cong thuc di bo khong doi, con tam do rut lai: 3 / 1,5 = 2 m.
SIGHT = 3.0
SCALE = 1.5
NEIGHBOR_RANGE, WALL_RANGE = 0.1, 0.02  # met, mac dinh cua JuPedSim


@dataclass(frozen=True)
class Result:
    evacuated: int
    remaining: int
    total_time: float
    switched: int  # so nguoi da doi cua it nhat mot lan
    mean_reaction: float  # giay


def enlarge(shape, k: float):
    return shapely.set_precision(affinity.scale(shape, k, k, origin=(0, 0)), 1e-6)


class Writer(jps.SqliteTrajectoryWriter):
    """Ghi quy dao theo met that, du mo phong chay tren mat bang phong to."""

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
    """plan: {khu: cua} theo phieu phan luong; khu khong co trong phieu di cua gan nhat.
    people: so khan gia, chon ngau nhien trong cac ghe; bo trong = kin ghe.
    audience: danh sach khan gia co nhom va nguoi di cung, thay cho people.
    scale: 1 = khong phong to, chi dung de doi chieu."""
    if unknown := set((plan or {}).values()) - set(open_exits):
        raise ValueError(f"Phieu phan luong dung cua khong mo: {sorted(unknown)}")
    rng = np.random.default_rng(seed)
    seats = stand.seats
    if audience is not None:
        if reroute and stand.tunnels:
            raise ValueError("Khan dai co ham rieng khong doi cua duoc sau khi vao loi bac")
        seats = [seats[p.seat] for p in audience]
    elif people is not None and people < len(seats):
        seats = [seats[i] for i in sorted(rng.choice(len(seats), people, replace=False))]
    out.unlink(missing_ok=True)
    frame_time = FRAME_TIME * (2 if len(seats) > CROWD else 1)
    k = min(scale, SIGHT / (SPEED_RANGE[1] * time_gap + 2 * radius)) if scale > 1 else 1
    writer = Writer(stand, k, output_file=out, every_nth_frame=round(frame_time / dt))
    sim = jps.Simulation(
        model=jps.CollisionFreeSpeedModelV2(),
        geometry=enlarge(stand.walkable, k),  # giu dai lung ghe: bo di thi nhanh hon nhung nguoi tran sang hang khac
        dt=dt,
        trajectory_writer=writer,
    )
    routes, doors = {}, {}
    for name in open_exits:
        stage = sim.add_exit_stage(enlarge(stand.exits[name], k))
        if stand.tunnels:
            # Di qua chan loi bac roi moi huong ra cua: duong di nhu cu, nhung JuPedSim tim
            # duong ngan hon nen moi buoc nhanh hon nhieu.
            foot = sim.add_waypoint_stage((stand.lanes[int(name) - 1] * k, 0.2 * k), 0.8 * k)
            journey = jps.JourneyDescription([foot, stage])
            journey.set_transition_for_stage(foot, jps.Transition.create_fixed_transition(stage))
            routes[name] = (sim.add_journey(journey), foot)
        else:
            routes[name] = (sim.add_journey(jps.JourneyDescription([stage])), stage)
        doors[name] = (stand.exits[name].centroid.x, -stand.depth)

    # Di thang ra giua loi di truoc roi moi huong ve cua. Neu nham cua ngay tu ghe thi
    # moi nguoi chen vao goc hang ghe va ket lai o do.
    row_routes = {}

    def row_route(x, y):
        if (x, y) not in row_routes:
            stage = sim.add_waypoint_stage((x * k, y * k), 0.1 * k)
            row_routes[x, y] = (sim.add_journey(jps.JourneyDescription([stage])), stage)
        return row_routes[x, y]

    speeds = np.clip(rng.normal(WALK_SPEED, 0.15, len(seats)), 0.8, 1.6)
    reactions = np.clip(
        rng.lognormal(np.log(REACTION_MEDIAN), REACTION_SIGMA, len(seats)), *REACTION_RANGE)
    if not react:  # thi nghiem: moi nguoi di ngay khi co hieu lenh
        reactions[:] = 0
    index = {p.seat: i for i, p in enumerate(audience or [])}
    pairs = [(i, index[p.mate]) for i, p in enumerate(audience or [])
             if p.mate in index and i < index[p.mate]]
    if audience is not None:
        speeds = draw_speeds([p.group for p in audience], rng)
        for i, p in enumerate(audience):
            if react and p.group == "assisted":
                reactions[i] += rng.uniform(*NOTICE_DELAY)
        for i, j in pairs:  # cung di mot luc, theo nguoi cham hon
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
                strength_geometry_repulsion=wall,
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

    def place(a):  # vi tri that, met
        return a.position[0] / k, a.position[1] / k

    def togo(a, position):  # con bao xa, de biet ai dang di truoc
        x, y = position
        return y + abs(x - stand.lanes[lanes[a]]) if a in in_row else y

    widths = door_widths(stand)
    aisles = [enlarge(area, k) for area in stand.aisles]
    total, on_stairs, switched = len(base), set(), set()
    in_row = set(base)
    next_check = REROUTE_EVERY
    left, last_exit = sim.agent_count(), 0.0
    while sim.agent_count() and sim.elapsed_time() < limit:
        if sim.agent_count() < left:
            left, last_exit = sim.agent_count(), sim.elapsed_time()
        elif sim.elapsed_time() - last_exit > stall:  # da ket, chay tiep cung vo ich
            break
        for a in [a for a, t in seated.items() if t <= sim.elapsed_time()]:
            del seated[a]
            pace(a)
        inside = [set(sim.agents_in_polygon(area)) for area in aisles]
        now = set().union(*inside)
        for a in now & in_row:
            if a in inside[lanes[a]]:  # di ngang qua loi bac khac thi chua re
                in_row.remove(a)
                sim.switch_agent_journey(a, *routes[target[a]])
        changed, on_stairs = now ^ on_stairs, now
        if pairs:  # nguoi di truoc cho nguoi di cung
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

        if reroute and sim.elapsed_time() >= next_check:
            next_check += REROUTE_EVERY
            # da buoc vao loi cua thi khong quay lai nua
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

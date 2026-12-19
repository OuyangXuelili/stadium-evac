"""Chay mot phuong an so tan bang JuPedSim, ghi quy dao ra file sqlite."""
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import jupedsim as jps
import numpy as np

from .rerouting import choose_doors, walk_distance
from .stand import Stand
from .zones import zone_of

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
FRAME_TIME = 0.2  # giay giua hai khung hinh duoc ghi
CONTROL_TIME = 0.25  # giay giua hai lan cap nhat toc do, loi di
REROUTE_EVERY = 2.0  # giay giua hai lan xem xet doi cua


@dataclass(frozen=True)
class Result:
    evacuated: int
    remaining: int
    total_time: float
    switched: int  # so nguoi da doi cua it nhat mot lan
    mean_reaction: float  # giay


def run(stand: Stand, open_exits: list[str], out: Path, reroute: bool = False,
        seed: int = 1, limit: float = 900, radius: float = RADIUS,
        time_gap: float = TIME_GAP, react: bool = True, stall: float = 90,
        wall: float = WALL_PUSH, dt: float = DT, plan: dict[str, str] | None = None,
        people: int | None = None,
        on_progress: Callable[[float, int], None] | None = None) -> Result:
    """plan: {khu: cua} theo phieu phan luong; khu khong co trong phieu di cua gan nhat.
    people: so khan gia, chon ngau nhien trong cac ghe; bo trong = kin ghe."""
    if unknown := set((plan or {}).values()) - set(open_exits):
        raise ValueError(f"Phieu phan luong dung cua khong mo: {sorted(unknown)}")
    rng = np.random.default_rng(seed)
    seats = stand.seats
    if people is not None and people < len(seats):
        seats = [seats[i] for i in sorted(rng.choice(len(seats), people, replace=False))]
    out.unlink(missing_ok=True)
    writer = jps.SqliteTrajectoryWriter(output_file=out, every_nth_frame=round(FRAME_TIME / dt))
    sim = jps.Simulation(
        model=jps.CollisionFreeSpeedModelV2(),
        geometry=stand.walkable,
        dt=dt,
        trajectory_writer=writer,
    )
    routes, doors = {}, {}
    for name in open_exits:
        stage = sim.add_exit_stage(stand.exits[name])
        routes[name] = (sim.add_journey(jps.JourneyDescription([stage])), stage)
        doors[name] = (stand.exits[name].centroid.x, -stand.depth)

    # Di thang ra giua loi di truoc roi moi huong ve cua. Neu nham cua ngay tu ghe thi
    # moi nguoi chen vao goc hang ghe va ket lai o do.
    row_routes = {}

    def row_route(x, y):
        if (x, y) not in row_routes:
            stage = sim.add_waypoint_stage((x, y), 0.1)
            row_routes[x, y] = (sim.add_journey(jps.JourneyDescription([stage])), stage)
        return row_routes[x, y]

    speeds = np.clip(rng.normal(WALK_SPEED, 0.15, len(seats)), 0.8, 1.6)
    reactions = np.clip(
        rng.lognormal(np.log(REACTION_MEDIAN), REACTION_SIGMA, len(seats)), *REACTION_RANGE)
    if not react:  # thi nghiem: moi nguoi di ngay khi co hieu lenh
        reactions[:] = 0
    base, target, seated = {}, {}, {}
    for (x, y), speed, reaction in zip(seats, speeds, reactions):
        # moi nguoi bat dau voi cua dang mo gan chan cau thang cua minh nhat
        foot = min((a.centroid.x for a in stand.aisles), key=lambda c: abs(c - x))
        nearest = min(open_exits, key=lambda n: walk_distance((foot, 0), doors[n]))
        nearest = (plan or {}).get(zone_of(stand, x, y), nearest)
        journey, stage = row_route(foot, y)
        agent = sim.add_agent(
            jps.CollisionFreeSpeedModelV2AgentParameters(
                position=(x, y), journey_id=journey, stage_id=stage,
                radius=radius, desired_speed=0.0, time_gap=time_gap,
                strength_geometry_repulsion=wall,
            )
        )
        base[agent], target[agent] = float(speed), nearest
        seated[agent] = float(reaction)
    out.with_suffix(".json").write_text(json.dumps(seated))  # trang xem can de to mau

    x0, _, x1, _ = next(iter(stand.exits.values())).bounds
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
            sim.agent(a).model.desired_speed = base[a]
            del seated[a]
        now = {a for area in stand.aisles for a in sim.agents_in_polygon(area)}
        for a in now - on_stairs:
            if a in in_row:
                in_row.remove(a)
                sim.switch_agent_journey(a, *routes[target[a]])
            sim.agent(a).model.desired_speed = base[a] * STAIR_FACTOR
        for a in on_stairs - now:
            sim.agent(a).model.desired_speed = base[a]
        on_stairs = now

        if reroute and sim.elapsed_time() >= next_check:
            next_check += REROUTE_EVERY
            # da buoc vao loi cua thi khong quay lai nua
            agents = {a.id: (a.position, target[a.id]) for a in sim.agents()
                      if a.position[1] > -stand.depth}
            changes = choose_doors(
                agents, doors, x1 - x0, WALK_SPEED,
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
    return Result(total - sim.agent_count(), sim.agent_count(), sim.elapsed_time(),
                  len(switched), float(reactions.mean()))

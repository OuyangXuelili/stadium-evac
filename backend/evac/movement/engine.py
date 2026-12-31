"""Chỗ duy nhất gọi JuPedSim. Muốn đổi thư viện mô phỏng thì viết lại file này, giữ nguyên các hàm của Crowd.

Bên ngoài chỉ dùng mét thật và giây. Việc phóng to mặt bằng để JuPedSim chạy nhanh nằm gọn trong này.
Thứ tự các phép nhân được giữ như bản trước khi tách, để số lẻ cuối không đổi và quỹ đạo trùng khít.

Nhận: vùng đi được, người, đích, tính bằng mét và giây. Trả: vị trí từng người sau mỗi bước."""
from importlib.metadata import version
from types import SimpleNamespace

import math

import jupedsim as jps
import shapely
from shapely import affinity

VERSION = version("jupedsim")
PUSH = 8.0  # lực đẩy giữa người với người, mặc định của JuPedSim
# Mô hình đi bộ không có tường cứng: tường chỉ là một lực đẩy. Người đang lách sát tường, bị chen ngang, có thể bước qua mép tường
# trong một bước, và JuPedSim dừng cả lượt. Bước dài nhất là 2 m/s * 0,05 s = 0,1 m, xa hơn mức này là lỗi khác, không đỡ.
STEP = 0.1
NOOK = 0.02  # mét, nửa bề ngang chỗ lõm tạm trên tường, hẹp hơn thân người nhiều nên không ai khác đi vào được
NEIGHBOR_RANGE, WALL_RANGE = 0.1, 0.02  # mét, mặc định của JuPedSim
BEHIND = 0.3  # mét, bằng bề ngang một người: trong một khối hai người, người sau đi đúng vết người trước, cách chừng này
TURNS = 1.6  # lần: khối hai người giữ khoảng cách an toàn gấp chừng này. Chọn sao cho ở khán đài nhỏ 384 người, ai cũng thành cặp thì ra hết
# bằng lúc ai cũng đi rời: 1,5 ra 116 giây, 1,7 ra 120, đi rời 118. Nhỏ hơn thì đi cùng lại nhanh hơn đi rời, là ăn gian
CATCH = 0.1  # mét mỗi lần ghi: người sau rút dần khoảng cách lúc mới nhập khối, không nhảy


def enlarge(shape, k: float):
    return shapely.set_precision(affinity.scale(shape, k, k, origin=(0, 0)), 1e-6)


class Double:
    """Hai người đi thành một khối. Mô phỏng chỉ giữ chỗ đứng người trước, người sau được suy ra trên vết người trước."""

    def __init__(self, mate: int, spot, front):
        self.mate, self.trail, self.lag = mate, [spot, front], math.dist(spot, front)

    def move(self, front) -> tuple[float, float]:
        if math.dist(front, self.trail[-1]) > 1e-9:
            self.trail.append(front)
        self.lag = max(BEHIND, self.lag - CATCH)
        left = self.lag
        for i in range(len(self.trail) - 1, 0, -1):
            (x1, y1), (x0, y0) = self.trail[i], self.trail[i - 1]
            far = math.hypot(x1 - x0, y1 - y0)
            if far >= left:
                del self.trail[:i - 1]
                return x1 + (x0 - x1) * left / far, y1 + (y0 - y1) * left / far
            left -= far
        return self.trail[0]


class _Writer(jps.SqliteTrajectoryWriter):
    """Ghi quỹ đạo theo mét thật, dù mô phỏng chạy trên mặt bằng phóng to."""

    def __init__(self, area, scale: float, doubles: dict, **options):
        super().__init__(**options)
        self.doubles = doubles
        self.scale, self.floor = scale, SimpleNamespace(as_wkt=lambda wkt=area.wkt: wkt)

    def real(self, sim):
        return SimpleNamespace(
            delta_time=sim.delta_time, iteration_count=sim.iteration_count, get_geometry=lambda: self.floor,
            agents=lambda: self.people(sim))

    def people(self, sim):
        for a in sim.agents():
            spot = a.position[0] / self.scale, a.position[1] / self.scale
            yield SimpleNamespace(id=a.id, position=spot, orientation=a.orientation)
            if a.id in self.doubles:
                yield SimpleNamespace(id=self.doubles[a.id].mate, position=self.doubles[a.id].move(spot), orientation=a.orientation)

    def begin_writing(self, simulation):
        super().begin_writing(self.real(simulation))

    def write_iteration_state(self, simulation):
        if simulation.iteration_count() % self.every_nth_frame() == 0:
            super().write_iteration_state(self.real(simulation))


def shortest_way(area, a: tuple[float, float], b: tuple[float, float]) -> list[tuple[float, float]]:
    """Đường ngắn nhất từ a tới b trên sàn, đúng đường mà người trong mô phỏng sẽ đi."""
    return jps.RoutingEngine(area).compute_waypoints(a, b)


def overlaps(a, b) -> bool:
    """Hai vùng có phần chung, không tính chạm nhau ở mép."""
    return a.intersection(b).area > 1e-6


class Crowd:
    """Một đám đông đang đi trên một mặt bằng. Đường đi (route) là cặp số do exit_route, row_route trả về."""

    def __init__(self, area, dt: float, scale: float = 1, out=None, every: int = 1):
        self.k, self.floor, self.points, self.exits = scale, area, [], []
        self.open = area  # phần sàn còn đi được, nhỏ đi sau close_area
        self.ground = area  # sàn đã đưa cho JuPedSim: như open, thêm các khe cụt của close_area
        self.pressed = {}  # {người đang bị ép qua mép tường: (lực đẩy sẽ trả lại, chỗ đứng lúc bị ép)}
        self.slips = []  # [(giây, người)]: mọi lần phải giữ người lại ở tường
        self.doubles = {}  # {người trước: Double} của các khối hai người còn trong mô phỏng
        self.writer = _Writer(area, scale, self.doubles, output_file=out, every_nth_frame=every) if out else None
        self.sim = jps.Simulation(
            model=jps.CollisionFreeSpeedModelV2(), geometry=enlarge(area, scale), dt=dt,
            trajectory_writer=self.writer)

    # mặt bằng và đường đi
    def exit_route(self, area, via=()):
        """Đi tới cửa ra. via: các điểm (x, y, cách bao nhiêu mét thì tính là đã qua) phải qua lần lượt."""
        k = self.k
        stage = self.sim.add_exit_stage(enlarge(area, k))
        self.exits.append(area)
        self.points += [(x, y) for x, y, _ in via]
        chain = [self.sim.add_waypoint_stage((x * k, y * k), reach * k) for x, y, reach in via] + [stage]
        journey = jps.JourneyDescription(chain)
        for here, there in zip(chain, chain[1:]):
            journey.set_transition_for_stage(here, jps.Transition.create_fixed_transition(there))
        return self.sim.add_journey(journey), chain[0]

    def point_route(self, x: float, y: float, reach: float):
        stage = self.sim.add_waypoint_stage((x * self.k, y * self.k), reach * self.k)
        self.points.append((x, y))
        return self.sim.add_journey(jps.JourneyDescription([stage])), stage

    def zone(self, area):
        """Vùng để hỏi ai đang ở trong, dùng với inside()."""
        return enlarge(area, self.k)

    def close_area(self, area) -> None:
        """Bỏ một khoảng khỏi vùng đi được lúc đang chạy. Trong khoảng đó không được còn ai (xem remove).

        JuPedSim không cho điểm dẫn đường hay phần sàn nào nằm rời ra ngoài, nên mỗi phần như vậy được nối
        với sàn chính bằng một khe cụt 2 cm. Người rộng hơn khe nhiều nên không ai lọt qua được."""
        # Cửa ra nằm trong vùng thì tách rời, không ai ra được nữa. Chỉ chạm mép thì cửa vẫn dùng được
        lost = [e for e in {e.wkb: e for e in self.exits}.values() if overlaps(e, area)]
        rest = self.floor.difference(shapely.unary_union([area, *(e.buffer(0.05) for e in lost)]))
        parts = sorted(getattr(rest, "geoms", [rest]), key=lambda g: -g.area)
        main, bits = parts[0], parts[1:]
        self.open = main
        # điểm nằm đúng trên mép cũng bị coi là ở ngoài nên phải nằm hẳn bên trong 2 cm
        inner = shapely.unary_union([g.buffer(-0.02) for g in parts])
        loose = [shapely.Point(p) for p in self.points]
        loose = bits + lost + [p.buffer(0.02) for p in loose if not inner.covers(p)]
        slits = loose + [shapely.shortest_line(g, main).buffer(0.01, cap_style="square") for g in loose if g.distance(main) > 0]
        self.ground = shapely.unary_union([main, *slits])
        try:
            self.sim.switch_geometry(enlarge(self.ground, self.k))
        except RuntimeError:  # có người đang ở ngoài mép tường
            if not self._hold(switch=True):
                raise

    def remove(self, people) -> None:
        for a in people:
            self.sim.mark_agent_for_removal(a)
        self.step(1)

    # giữ người ở trong tường
    def _hold(self, switch: bool = False) -> bool:
        """Giữ người vừa bị ép qua mép tường: khoét một chỗ lõm đúng bằng chỗ họ đứng, và thôi để người khác đẩy họ, cho tới khi
        họ tự bước lại vào trong. Vẫn là người đó, vẫn đường đi đó. Không ai ở ngoài thì mặt bằng y như cũ.

        switch: mặt bằng vừa đổi. Trả về False nếu không có ai ở ngoài mà đỡ được, tức là lỗi khác."""
        shape = enlarge(self.ground, self.k)
        inside = shape.buffer(-1e-3)
        shapely.prepare(inside)
        out = {a.id: a.position for a in self.sim.agents() if not inside.covers(shapely.Point(a.position))}
        margin = shape.buffer(-NOOK / 2 * self.k)
        out |= {a: p for a in self.pressed.keys() - out.keys() if self._here(a) and not margin.covers(shapely.Point(p := self.sim.agent(a).position))}
        if any(shape.distance(shapely.Point(p)) > STEP * self.k for p in out.values()):
            return False
        for a in self.pressed.keys() - out.keys():
            push, _ = self.pressed.pop(a)
            if self._here(a):
                self.sim.agent(a).model.strength_neighbor_repulsion = push
            switch = True
        for a, p in out.items():
            if a not in self.pressed:
                self.slips.append((self.time, a))
                self.pressed[a] = self.sim.agent(a).model.strength_neighbor_repulsion, p
                self.sim.agent(a).model.strength_neighbor_repulsion = 0.0
            elif self.pressed[a][1] == p:
                continue
            self.pressed[a], switch = (self.pressed[a][0], p), True
        if switch:
            nooks = [self._nook(shape, p) for _, p in self.pressed.values()]
            self.sim.switch_geometry(shapely.set_precision(shapely.unary_union([shape, *nooks]), 1e-6) if nooks else shape)
        return bool(out)

    def _nook(self, shape, spot):
        """Chỗ lõm trên tường, từ chỗ đứng vào tới hẳn trong sàn."""
        here, wide = shapely.Point(spot), NOOK * self.k
        room = shape.buffer(-2 * wide)
        return shapely.shortest_line(here, room).buffer(wide, cap_style="square")

    def _here(self, person: int) -> bool:
        try:
            return bool(self.sim.agent(person))
        except RuntimeError:  # đã ra khỏi mô phỏng
            return False

    # người
    def add(self, x: float, y: float, route, radius: float, time_gap: float, wall: float = 5.0, speed: float = 0.0) -> int:
        k, (journey, stage) = self.k, route
        return self.sim.add_agent(jps.CollisionFreeSpeedModelV2AgentParameters(
            position=(x * k, y * k), journey_id=journey, stage_id=stage,
            radius=radius * k, desired_speed=speed * k, time_gap=time_gap,
            strength_geometry_repulsion=wall, strength_neighbor_repulsion=PUSH,
            range_neighbor_repulsion=NEIGHBOR_RANGE * k, range_geometry_repulsion=WALL_RANGE * k))

    def join(self, front: int, mate: int) -> None:
        """Hai người thành một khối. Khối giữ khoảng cách xa hơn một người (TURNS), nên qua chỗ hẹp vẫn tốn lượt
        của hai người. Gọi ngay trước step(): người sau chỉ rời mô phỏng ở bước kế tiếp."""
        self.doubles[front] = Double(mate, self.place(mate), self.place(front))
        self.sim.agent(front).model.time_gap *= TURNS
        self.sim.mark_agent_for_removal(mate)

    def set_speed(self, person: int, speed: float, *factors: float) -> None:
        value = self.k * speed
        for f in factors:
            value *= f
        self.sim.agent(person).model.desired_speed = value

    def set_body(self, person: int, radius: float, push: float) -> None:
        model = self.sim.agent(person).model
        model.radius = radius * self.k
        if person in self.pressed:  # đang được giữ ở tường: nhớ lại, trả sau
            self.pressed[person] = push, self.pressed[person][1]
        else:
            model.strength_neighbor_repulsion = push

    def send(self, person: int, route) -> None:
        self.sim.switch_agent_journey(person, *route)

    def step_aside(self, person: int, x: float, y: float):
        """Tạm đứng sang chỗ này. Trả về thứ cần đưa lại cho resume() để đi tiếp đường cũ."""
        agent = self.sim.agent(person)
        before, side = (agent.journey_id, agent.stage_id), self.point_route(x, y, 0.02)
        self.send(person, side)
        return before, side[0]

    def resume(self, person: int, kept) -> None:
        before, side = kept
        if self.sim.agent(person).journey_id == side:  # trong lúc đứng nép mà đã được chỉ đường khác thì đi đường đó
            self.send(person, before)

    def _real(self, position):
        return position[0] / self.k, position[1] / self.k

    def place(self, person: int) -> tuple[float, float]:
        return self._real(self.sim.agent(person).position)

    def heading(self, person: int) -> tuple[float, float, float]:
        """Hướng từ chỗ đứng tới điểm đang đi tới (vectơ đơn vị), và còn cách điểm đó bao nhiêu mét."""
        agent = self.sim.agent(person)
        dx, dy = agent.target[0] - agent.position[0], agent.target[1] - agent.position[1]
        far = math.hypot(dx, dy) or 1.0
        return dx / far, dy / far, far / self.k

    def places(self) -> dict[int, tuple[float, float]]:
        return {a.id: self._real(a.position) for a in self.sim.agents()}

    def near(self, person: int, distance: float) -> list[int]:
        return list(self.sim.agents_in_range(self.sim.agent(person).position, distance * self.k))

    def inside(self, zone) -> set[int]:
        return set(self.sim.agents_in_polygon(zone))

    # thời gian
    @property
    def count(self) -> int:
        """Số người, một khối hai người tính là hai."""
        return self.sim.agent_count() + len(self.doubles)

    @property
    def time(self) -> float:
        return self.sim.elapsed_time()

    def step(self, times: int) -> None:
        end, caught = self.sim.iteration_count() + times, None
        while (now := self.sim.iteration_count()) < end:
            try:
                self.sim.iterate(end - now)
            except RuntimeError:
                # JuPedSim báo lỗi trước khi ai kịp bước, nên giữ người ở ngoài lại rồi đi tiếp đúng bước này
                if caught == now or not self._hold():
                    raise
                caught = now
        if self.pressed:
            self._hold()
        if self.doubles:
            here = {a.id for a in self.sim.agents()}
            for a in self.doubles.keys() - here:
                del self.doubles[a]

    def close(self) -> None:
        if self.writer:
            self.writer.close()

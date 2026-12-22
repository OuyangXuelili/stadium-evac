"""Do luu luong qua mot loi hep 1,2 m de chinh thong so: uv run python -m scripts.calibrate"""
import itertools
from concurrent.futures import ProcessPoolExecutor

import jupedsim as jps
from shapely import box, union_all

WIDTH = 1.2
PEOPLE = 130


def flow(job) -> tuple:
    radius, gap, stairs = job
    length = 6.0 if stairs else 1.5
    hall = box(-4, 0, 4, 8)
    neck = box(-WIDTH / 2, -length, WIDTH / 2, 0.1)
    sim = jps.Simulation(model=jps.CollisionFreeSpeedModelV2(), geometry=union_all([hall, neck]), dt=0.05)
    stage = sim.add_exit_stage(box(-WIDTH / 2, -length, WIDTH / 2, -length + 0.4))
    journey = sim.add_journey(jps.JourneyDescription([stage]))
    spots = [(-3.5 + 0.55 * i, 0.6 + 0.55 * j) for j in range(13) for i in range(13)][:PEOPLE]
    for p in spots:
        sim.add_agent(jps.CollisionFreeSpeedModelV2AgentParameters(
            position=p, journey_id=journey, stage_id=stage, radius=radius, desired_speed=1.2, time_gap=gap))
    slow, times = set(), {}
    while sim.agent_count() > 20 and sim.elapsed_time() < 240:
        if stairs:
            now = set(sim.agents_in_polygon(neck))
            for a in now - slow:
                sim.agent(a).model.desired_speed = 0.6
            slow = now
        sim.iterate(2)
        times.setdefault(PEOPLE - sim.agent_count(), sim.elapsed_time())
    # bo 20 nguoi dau va 20 nguoi cuoi, chi lay doan dong deu
    start = min(n for n in times if n >= 20)
    end = max(times)
    return radius, gap, stairs, (end - start) / (times[end] - times[start]) / WIDTH * 60, end


if __name__ == "__main__":
    jobs = list(itertools.product([0.15, 0.2], [0.8, 1.06, 1.3, 1.6], [False, True]))
    with ProcessPoolExecutor(5) as pool:
        for radius, gap, stairs, rate, end in pool.map(flow, jobs):
            print(f"ban kinh {radius} gian cach {gap} {'cau thang' if stairs else 'cua      '}: {rate:5.0f} nguoi/phut/m (den nguoi {end})", flush=True)

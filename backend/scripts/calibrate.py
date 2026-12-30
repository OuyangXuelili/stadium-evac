"""Do luu luong qua mot loi hep 1,2 m de chinh thong so: uv run python -m scripts.calibrate"""
import itertools
from concurrent.futures import ProcessPoolExecutor

from shapely import box, union_all

from evac.movement.engine import Crowd

WIDTH = 1.2
PEOPLE = 130


def flow(job) -> tuple:
    radius, gap, stairs = job
    length = 6.0 if stairs else 1.5
    hall = box(-4, 0, 4, 8)
    neck = box(-WIDTH / 2, -length, WIDTH / 2, 0.1)
    crowd = Crowd(union_all([hall, neck]), dt=0.05)
    route = crowd.exit_route(box(-WIDTH / 2, -length, WIDTH / 2, -length + 0.4))
    spots = [(-3.5 + 0.55 * i, 0.6 + 0.55 * j) for j in range(13) for i in range(13)][:PEOPLE]
    for p in spots:
        crowd.add(*p, route, radius, gap, speed=1.2)
    slow, times = set(), {}
    while crowd.count > 20 and crowd.time < 240:
        if stairs:
            now = crowd.inside(neck)
            for a in now - slow:
                crowd.set_speed(a, 0.6)
            slow = now
        crowd.step(2)
        times.setdefault(PEOPLE - crowd.count, crowd.time)
    # bo 20 nguoi dau va 20 nguoi cuoi, chi lay doan dong deu
    start = min(n for n in times if n >= 20)
    end = max(times)
    return radius, gap, stairs, (end - start) / (times[end] - times[start]) / WIDTH * 60, end


if __name__ == "__main__":
    jobs = list(itertools.product([0.15, 0.2], [0.8, 1.06, 1.3, 1.6], [False, True]))
    with ProcessPoolExecutor(5) as pool:
        for radius, gap, stairs, rate, end in pool.map(flow, jobs):
            print(f"ban kinh {radius} gian cach {gap} {'cau thang' if stairs else 'cua      '}: {rate:5.0f} nguoi/phut/m (den nguoi {end})", flush=True)

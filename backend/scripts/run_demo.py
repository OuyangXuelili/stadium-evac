"""Chay ba phuong an cho khan dai mau va tao trang xem: uv run python -m scripts.run_demo"""
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path

from evac.simulate import run
from evac.layout.stand import StandSpec, build_stand

OUT = Path(__file__).parents[1] / "output"
SPEC = StandSpec()
SCENARIOS = {
    "A": {"open_exits": ["1", "2", "3", "4"], "reroute": False},
    "B": {"open_exits": ["2", "3", "4"], "reroute": False},
    "C": {"open_exits": ["2", "3", "4"], "reroute": True},
}
SEEDS = [1, 2, 3]  # moi luot co toc do di khac nhau; trang xem chieu luot dau


def simulate(job):
    key, seed = job
    start = time.time()
    result = asdict(run(build_stand(SPEC), out=OUT / f"{key}-{seed}.sqlite", seed=seed, **SCENARIOS[key]))
    return key, seed, result | {"wall": round(time.time() - start, 1)}


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    if "--view-only" not in sys.argv:
        results = {k: {} for k in SCENARIOS}
        with ProcessPoolExecutor(3) as pool:  # chua lai nhan CPU cho may dung viec khac
            for key, seed, result in pool.map(simulate, [(k, s) for s in SEEDS for k in SCENARIOS]):
                results[key][seed] = result
                print(key, seed, result, flush=True)
        (OUT / "results.json").write_text(json.dumps(results))
    from evac.analysis.viewer import write_page

    print(write_page(build_stand(SPEC), SCENARIOS, SEEDS, OUT))

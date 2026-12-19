"""Chay mot luot mo phong trong tien trinh rieng, ghi tien do vao co so du lieu."""
import gzip
import json
import logging
import time

from evac.simulate import run as simulate
from evac.stand import StandSpec, build_stand
from evac.viewer import analyse

from .db import DATA, engine, update

log = logging.getLogger(__name__)
TIME_LIMIT = 1800  # giay mo phong
PROGRESS_EVERY = 2.0  # giay that giua hai lan ghi tien do


def start_worker() -> None:
    engine.dispose(close=False)  # moi tien trinh tu mo ket noi rieng


def execute(run_id: str, request: dict) -> None:
    db = DATA / f"{run_id}.sqlite"
    last = 0.0

    def progress(sim_time: float, remaining: int) -> None:
        nonlocal last
        if time.monotonic() - last >= PROGRESS_EVERY:
            last = time.monotonic()
            update(run_id, sim_time=sim_time, remaining=remaining)

    try:
        update(run_id, status="running")
        stand = build_stand(StandSpec(**request["spec"]))
        opened = [d for d in stand.exits if d not in request["blocked"]]
        result = simulate(
            stand, opened, db, reroute=request["mode"] == "reroute", seed=request["seed"],
            limit=TIME_LIMIT, plan=request["plan"], people=request["people"], on_progress=progress)
        detail = analyse(stand, db, opened)
        # 2,5 khung hinh moi giay la du de xem, file nho di mot nua
        frames = {"fps": detail["fps"] / 2, "frames": detail.pop("frames")[::2]}
        with gzip.open(DATA / f"{run_id}.frames.json.gz", "wt", encoding="utf-8") as f:
            json.dump(frames, f, separators=(",", ":"))
        summary = {
            "total_time": result.total_time,
            "evacuated": result.evacuated,
            "remaining": result.remaining,
            "switched": result.switched,
            "half_time": detail["half"],
            "mean_wait": detail["wait"],
            "peak_density": detail["peak"],
            "peak_door": detail["peak_door"],
            "used": detail["used"],
        }
        update(run_id, status="done", summary=summary,
               sim_time=result.total_time, remaining=result.remaining)
    except Exception as e:  # ghi lai de web bao loi, khong de luot chay treo mai
        log.exception("Luot %s loi", run_id)
        update(run_id, status="failed", error=str(e)[:500])
    finally:
        db.unlink(missing_ok=True)
        db.with_suffix(".json").unlink(missing_ok=True)

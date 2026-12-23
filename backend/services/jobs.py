"""Chạy một lượt mô phỏng trong tiến trình riêng, ghi tiến độ vào cơ sở dữ liệu."""
import gc
import gzip
import json
import logging
import tempfile
import time
from pathlib import Path

from sqlalchemy import select, update

from evac.audience import Person
from evac.simulate import run as simulate
from evac.drawing import stand_from
from evac.viewer import analyse

from db import DATA, Option, Run, engine, session

log = logging.getLogger(__name__)
TIME_LIMIT = 1800  # giây mô phỏng
PROGRESS_EVERY = 2.0  # giây thật giữa hai lần ghi tiến độ


class Canceled(Exception):
    pass


def start_worker() -> None:
    engine.dispose(close=False)  # mỗi tiến trình tự mở kết nối riêng


def save(org: str, run_id: str, **values) -> None:
    """Ghi vào lượt chạy. Người dùng đã hủy thì dừng lại, không ghi đè lên trạng thái hủy."""
    with session() as s:
        changed = s.execute(update(Run).where(
            Run.id == run_id, Run.status.in_(["queued", "running"]),
            Run.option_id.in_(select(Option.id).where(Option.organization_id == org)))
            .values(**values)).rowcount
        s.commit()
    if not changed:
        raise Canceled


def execute(org: str, run_id: str, request: dict, seed: int) -> None:
    try:
        save(org, run_id, status="running")
        # Windows có khi còn giữ file quỹ đạo một lúc, không vì vậy mà báo lỗi lượt chạy
        with tempfile.TemporaryDirectory(prefix="evac-", ignore_cleanup_errors=True) as tmp:
            try:
                _execute(org, run_id, request, seed, Path(tmp) / "run.sqlite")
            finally:
                gc.collect()  # đóng kết nối SQLite mà PedPy còn để mở, để xóa được file
    except Canceled:
        pass
    except Exception as e:  # ghi lại để web báo lỗi, không để lượt chạy treo mãi
        log.exception("Luot %s loi", run_id)
        try:
            save(org, run_id, status="failed", error=str(e)[:500])
        except Canceled:
            pass


def _execute(org: str, run_id: str, request: dict, seed: int, db: Path) -> None:
    last = 0.0

    def progress(sim_time: float, remaining: int) -> None:
        nonlocal last
        if time.monotonic() - last >= PROGRESS_EVERY:
            last = time.monotonic()
            save(org, run_id, sim_time=sim_time, remaining=remaining)

    stand = stand_from(request["spec"])
    opened = [d for d in stand.exits if d not in request["blocked"]]
    result = simulate(
        stand, opened, db, reroute=request["mode"] == "reroute", seed=seed,
        limit=TIME_LIMIT, plan=request["plan"], people=request["people"], on_progress=progress,
        audience=[Person(**p) for p in request["audience"]] if request.get("audience") else None)
    save(org, run_id, sim_time=result.total_time, remaining=result.remaining)
    detail = analyse(stand, db, opened)
    # bỏ một nửa số khung hình: vẫn đủ để xem, file nhỏ đi một nửa
    frames = {"fps": detail["fps"] / 2, "frames": detail["frames"][::2]}
    with gzip.open(DATA / f"{run_id}.frames.json.gz", "wt", encoding="utf-8") as f:
        json.dump(frames, f, separators=(",", ":"))
    save(org, run_id, status="done", summary={
        "total_time": result.total_time,
        "evacuated": result.evacuated,
        "remaining": result.remaining,
        "switched": result.switched,
        "half_time": detail["half"],
        "t95": detail["t95"],
        "mean_wait": detail["wait"],
        "peak_density": detail["peak"],
        "peak_door": detail["peak_door"],
        "used": detail["used"],
        "groups": detail["groups"],
        "pairs": detail["pairs"],
        "hotspots": detail["hotspots"],
        "cameras": detail["cameras"],
    })

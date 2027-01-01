"""Chạy một lượt mô phỏng trong tiến trình riêng, ghi tiến độ vào cơ sở dữ liệu.

Nhận: mã lượt đang giữ. Trả: file chuyển động và số liệu của lượt đó."""
import gc
import gzip
import json
import logging
import math
import multiprocessing
import os
import sqlite3
import tempfile
import threading
import time
from contextlib import closing
from pathlib import Path

from sqlalchemy import select, update

from evac.audience import Person
from evac.simulate import run as simulate
from evac.layout.drawing import stand_from
from evac.analysis.viewer import analyse
from evac.layout.wheelchair import places, waiting

from db import DATA, Option, Run, engine, session

from . import tier
from scenarios.situation import hazard

log = logging.getLogger(__name__)
TIME_LIMIT = 1800  # giây mô phỏng
PROGRESS_EVERY = 2.0  # giây thật giữa hai lần ghi tiến độ


class Canceled(Exception):
    pass


def by_mark(db: Path, notes: dict, marks: list[dict], fps: float, limits: dict | None = None) -> dict:
    """Kết quả theo khu, hạng vé, mức ưu tiên. Lõi ghi notes["group"] đúng thứ tự khán giả, nên ghép được với marks.
    Các khối xe lăn đứng sau khán giả và không thuộc khu vé nào, kết quả của họ nằm ở nhóm wheelchair."""
    with closing(sqlite3.connect(db)) as c:
        last = {a: f / fps for a, f in c.execute("SELECT id, MAX(frame) FROM trajectory_data GROUP BY id")}
    agents, stuck = [int(a) for a, g in notes["group"].items() if g != "wheelchair"], set(notes["stuck"])
    if len(agents) != len(marks):
        raise ValueError("Số người trong kết quả không khớp danh sách khán giả")
    result = {}
    for kind in ("areas", "classes", "ranks"):
        members = {}
        for a, mark in zip(agents, marks):
            members.setdefault(mark[kind], []).append(a)
        result[kind] = {}
        for name, ids in sorted(members.items()):
            times = sorted(last[a] for a in ids if a not in stuck)
            result[kind][name] = {"people": len(ids), "remaining": len(ids) - len(times),
                                  "total_time": times[-1] if times else None,
                                  "t95": times[math.ceil(len(times) * 0.95) - 1] if times else None}
    for name, limit in (limits or {}).items():
        if name in result["areas"]:
            result["areas"][name]["limit"] = limit
    return result


def start_worker() -> None:
    engine.dispose(close=False)  # mỗi tiến trình tự mở kết nối riêng
    if boss := multiprocessing.parent_process():  # cha bị tắt ngang thì con thoát theo, không nằm lại giữ RAM
        threading.Thread(target=lambda: (boss.join(), os._exit(1)), daemon=True).start()


def save(org: str, run_id: str, owner: str, **values) -> None:
    """Ghi vào lượt chạy. Người dùng đã hủy, hoặc lượt đã về tay tiến trình khác, thì dừng lại chứ không ghi đè."""
    with session() as s:
        changed = s.execute(update(Run).where(
            Run.id == run_id, Run.status == "running", Run.owner == owner,
            Run.option_id.in_(select(Option.id).where(Option.organization_id == org)))
            .values(**values)).rowcount
        s.commit()
    if not changed:
        raise Canceled


def execute(org: str, run_id: str, owner: str, prepare) -> None:
    """prepare() trả về (dữ liệu đầu vào, seed); lỗi ở bước này cũng được ghi vào lượt chạy."""
    try:
        request, seed = prepare()
        # Windows có khi còn giữ file quỹ đạo một lúc, không vì vậy mà báo lỗi lượt chạy
        with tempfile.TemporaryDirectory(prefix="evac-", ignore_cleanup_errors=True) as tmp:
            try:
                _execute(org, run_id, owner, request, seed, Path(tmp) / "run.sqlite")
            finally:
                gc.collect()  # đóng kết nối SQLite mà PedPy còn để mở, để xóa được file
    except Canceled:
        pass
    except Exception as e:  # ghi lại để web báo lỗi, không để lượt chạy treo mãi
        log.exception("Luot %s loi", run_id)
        try:
            save(org, run_id, owner, status="failed", error=str(getattr(e, "detail", None) or e)[:500])
        except Canceled:
            pass


def _execute(org: str, run_id: str, owner: str, request: dict, seed: int, db: Path) -> None:
    last = 0.0

    def progress(sim_time: float, remaining: int) -> None:
        nonlocal last
        if time.monotonic() - last >= PROGRESS_EVERY:
            last = time.monotonic()
            save(org, run_id, owner, sim_time=sim_time, remaining=remaining)

    if request.get("tier"):
        done = tier.execute(request, seed, db, tier.film_of(run_id), progress)
        return save(org, run_id, owner, status="done", sim_time=done["total_time"], remaining=done["remaining"], summary=done)
    stand = stand_from(request["spec"])
    opened = [d for d in stand.exits if d not in request["blocked"]]
    result = simulate(
        stand, opened, db, reroute=request["mode"] == "reroute", seed=seed,
        limit=TIME_LIMIT, plan=request["plan"], people=request["people"], on_progress=progress,
        audience=[Person(**p) for p in request["audience"]] if request.get("audience") is not None else None,
        incident=hazard(request["incident"]).for_engine(led=request["mode"] == "led") if request.get("incident") else None,
        chairs=request.get("chairs"))
    save(org, run_id, owner, sim_time=result.total_time, remaining=result.remaining)
    detail = analyse(stand, db, opened)
    marks = {}
    if request.get("marks"):
        marks = by_mark(db, json.loads(db.with_suffix(".json").read_text()), request["marks"], detail["fps"], request.get("limits"))
    # bỏ một nửa số khung hình: vẫn đủ để xem, file nhỏ đi một nửa
    frames = {"fps": detail["fps"] / 2, "frames": detail["frames"][::2]}
    with gzip.open(DATA / f"{run_id}.frames.json.gz", "wt", encoding="utf-8") as f:
        json.dump(frames, f, separators=(",", ":"))
    save(org, run_id, owner, status="done", summary={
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
        **marks,
        "incident": detail["incident"],
        "pairs": detail["pairs"],
        "chairs": {"places": places(stand), "waiting": waiting(stand, opened, request.get("chairs"))} if stand.bays else None,
        "hotspots": detail["hotspots"],
        "cameras": detail["cameras"],
    })

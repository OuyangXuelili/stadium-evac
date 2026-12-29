"""Hàng đợi các lượt mô phỏng, nằm ngay trong database.

Web chỉ ghi lượt chạy với trạng thái queued. Tiến trình chạy mô phỏng (worker.py) tự lấy lượt cũ nhất ra chạy, nên tắt web
không làm mất lượt nào. Người giữ lượt phải báo còn sống mỗi 10 giây; im quá LOST giây thì lượt quay lại hàng đợi,
chạy lại từ đầu với đúng seed cũ nên kết quả không đổi.

Nhận: các lượt trạng thái queued. Trả: lượt được giao cho tiến trình chạy, lượt mất thì trả lại hàng đợi."""
import ctypes
import logging
import multiprocessing
import os
import threading
import time
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from types import SimpleNamespace
from uuid import uuid4

from sqlalchemy import case, delete, func, or_, select, update

from db import Option, Run, Worker, session

from . import jobs
from .request import CORE
from workflow import Workflow

log = logging.getLogger(__name__)
LOST = 60.0  # giây im lặng thì coi như người giữ lượt đã chết
TRIES = 3  # lượt làm sập tiến trình tới lần này thì báo lỗi, không thử mãi
IDLE = 1.0  # giây giữa hai lần ngó hàng đợi


def memory_gb() -> float:
    """RAM của máy, GB."""
    if os.name != "nt":
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
    kb = ctypes.c_ulonglong()
    ctypes.windll.kernel32.GetPhysicallyInstalledSystemMemory(ctypes.byref(kb))
    return kb.value / 2**20


# Mỗi lượt dùng một nhân thật và khoảng 1 GB RAM. Chừa một nhân, và 5 GB cho Windows, database, web, trình duyệt
SLOTS = max(1, min((os.cpu_count() or 4) // 2 - 1, int((memory_gb() - 5) / 1.2)))


def give_back(*which) -> int:
    """Đưa lượt đang chạy về hàng đợi, thử quá nhiều lần thì báo lỗi. Trả về số lượt."""
    with session() as s:
        back = s.execute(update(Run).where(Run.status == "running", *which).values(
            status=case((Run.tries >= TRIES, "failed"), else_="queued"),
            error=case((Run.tries >= TRIES, f"Đã thử {TRIES} lần nhưng tiến trình đều dừng giữa chừng, có thể do thiếu RAM"), else_=None),
            owner=None, beat=None, sim_time=0)).rowcount
        s.commit()
    return back


def recover() -> int:
    """Các lượt mất người giữ: lâu không báo còn sống."""
    return give_back(or_(Run.beat.is_(None), Run.beat < time.time() - LOST))


def claim(owner: str) -> tuple[str, str] | None:
    """Lấy một lượt: (tổ chức, mã lượt). Nhiều tiến trình cùng lấy thì mỗi lượt chỉ một bên được."""
    with session() as s:
        waiting = s.execute(select(Run.id, Option.organization_id).join(Option, Option.id == Run.option_id).where(
            Run.status == "queued").order_by(Run.later, Option.created, Run.seed).limit(10)).all()
        for run_id, org in waiting:
            won = s.execute(update(Run).where(Run.id == run_id, Run.status == "queued").values(
                status="running", owner=owner, beat=time.time(), tries=Run.tries + 1, error=None)).rowcount
            s.commit()
            if won:
                return org, run_id
    return None


def work(org: str, run_id: str, owner: str) -> None:
    """Chạy một lượt đã lấy, trong tiến trình con."""
    def prepare():
        with session() as s:
            run = s.get(Run, run_id)
            if run.engine_version != CORE:
                raise ValueError("Lõi mô phỏng đã đổi từ lúc tạo lượt này. Hãy tắt mở lại chương trình rồi chạy lại kịch bản")
            actor = SimpleNamespace(organization_id=org, user_id=None, role="engineer")
            w, option = Workflow(s, actor), s.get(Option, run.option_id)
            return w.tier_job(option) if option.request.get("tier") else w.job(option), run.seed

    stop = threading.Event()

    def alive():
        while not stop.wait(LOST / 6):
            try:
                with session() as s:
                    s.execute(update(Run).where(Run.id == run_id, Run.owner == owner).values(beat=time.time()))
                    s.commit()
            except Exception:  # database bận hoặc vừa khởi động lại: lần sau báo tiếp
                log.warning("Chưa báo được lượt %s còn chạy", run_id)

    threading.Thread(target=alive, daemon=True).start()
    try:
        jobs.execute(org, run_id, owner, prepare)
    finally:
        stop.set()


class Runner:
    """Giữ đúng `slots` lượt chạy cùng lúc. Dùng chung cho worker.py và cho web khi chạy thử một mình."""

    def __init__(self, slots: int | None = None):
        self.slots = slots or int(os.getenv("EVAC_WORKERS") or 0) or SLOTS
        self.id, self.stopping = uuid4().hex, threading.Event()
        self.pool = self.fresh()

    def fresh(self):
        # spawn: tiến trình con tự mở kết nối database. Mặc định trên Linux là chép nguyên tiến trình cha, dùng chung kết nối
        # đang mở, làm SQLite báo "database is locked" và PostgreSQL lẫn câu trả lời. Windows luôn là spawn
        return ProcessPoolExecutor(self.slots, multiprocessing.get_context("spawn"), jobs.start_worker)

    def loop(self, until_empty=False) -> None:
        """until_empty: hết lượt chờ thì dừng, để trả RAM cho máy."""
        busy, seen = {}, 0.0  # việc đang giao cho tiến trình con: mã lượt
        while not self.stopping.is_set():
            try:
                if time.time() - seen > LOST / 6:
                    seen = time.time()
                    self.report([run_id for f, run_id in busy.items() if not f.done()])
                    recover()
                broken = any(isinstance(f.exception(), BrokenProcessPool) for f in busy if f.done())
                busy = {f: run_id for f, run_id in busy.items() if not f.done()}
                if broken:  # một tiến trình con sập là cả nhóm hỏng, lượt nào nhóm đang giữ cũng phải chạy lại
                    self.pool.shutdown(wait=False, cancel_futures=True)
                    self.pool, busy = self.fresh(), {}
                    give_back(Run.owner == self.id)
                got = claim(self.id) if len(busy) < self.slots else None
                if got:
                    try:
                        busy[self.pool.submit(work, *got, self.id)] = got[1]
                    except BrokenProcessPool:  # nhóm đã hỏng từ trước lúc giao việc
                        self.pool = self.fresh()
                        give_back(Run.id == got[1], Run.owner == self.id)
                    continue
                if until_empty and not busy:
                    return
            except Exception:
                log.exception("Hàng đợi gặp lỗi, sẽ thử lại")
            self.stopping.wait(IDLE)

    def report(self, held=()) -> None:
        """Báo mình còn sống, và báo thay cho các lượt đang giữ: máy thiếu RAM thì tiến trình con mở lâu hơn LOST giây,
        chưa kịp tự báo đã bị coi là chết và lượt bị giao lần nữa."""
        with session() as s:
            if held:
                s.execute(update(Run).where(Run.id.in_(held), Run.owner == self.id, Run.status == "running").values(beat=time.time()))
            s.merge(Worker(id=self.id, core=CORE, slots=self.slots, beat=time.time()))
            s.execute(delete(Worker).where(Worker.beat < time.time() - 86400))
            s.commit()

    def start(self) -> None:
        self.thread = threading.Thread(target=self.loop, daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self.stopping.set()
        self.pool.shutdown(wait=False, cancel_futures=True)
        with session() as s:
            s.execute(delete(Worker).where(Worker.id == self.id))
            s.commit()


def state(s, org: str) -> dict:
    """Còn bao nhiêu lượt chờ, đang chạy, và có tiến trình nào nhận việc không."""
    count = dict(s.execute(select(Run.status, func.count()).join(Option, Option.id == Run.option_id).where(
        Option.organization_id == org, Run.status.in_(["queued", "running"])).group_by(Run.status)).all())
    alive = s.scalars(select(Worker).where(Worker.beat > time.time() - LOST)).all()
    return {"queued": count.get("queued", 0), "running": count.get("running", 0),
            "workers": len(alive), "slots": sum(w.slots for w in alive), "same_core": all(w.core == CORE for w in alive)}

"""Hàng đợi: tắt web không mất lượt nào, tiến trình chết thì lượt chạy lại đúng seed cũ."""
import importlib
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.test_api import SMALL, credentials, login, start


@pytest.fixture
def web(monkeypatch):
    """Web không tự chạy mô phỏng. Ra khỏi khối with là web đã tắt."""
    monkeypatch.setenv("EVAC_WORKERS", "0")
    main = importlib.import_module("api.main")
    from db import User, session
    from accounts.auth import Account, provision

    def open_web():
        return TestClient(main.app, base_url="http://localhost/api/v1/")
    with open_web(), session() as s:
        if not s.query(User).filter_by(email=credentials("engineer")["email"]).count():
            provision(s, "initial", Account(**credentials("engineer"), role="engineer"))
    return open_web


def worker():
    subprocess.run([sys.executable, "worker.py", "--luot", "1", "--het-thi-tat"], check=True, timeout=100,
                   cwd=Path(__file__).parents[1])


def order(web, repeats=1):
    with web() as c:
        login(c, "engineer")
        r = start(c, {"spec": SMALL, "people": 4, "repeats": repeats})
        assert r.status_code == 202, r.text
        assert c.get("queue").json() | {"same_core": True} == {
            "queued": repeats, "running": 0, "workers": 0, "slots": 0, "same_core": True}
        return [x["id"] for x in r.json()["runs"]]


def look(ids):
    from db import Run, session
    with session() as s:
        return [s.get(Run, i) for i in ids]


def running(pid: int) -> bool:
    if sys.platform == "win32":
        return str(pid) in subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def test_runs_finish_after_web_is_closed(web):
    ids = order(web, 2)
    assert {r.status for r in look(ids)} == {"queued"}
    worker()
    done = look(ids)
    assert [(r.status, r.error, r.tries) for r in done] == [("done", None, 1)] * 2

    # tiến trình giữ lượt chết giữa chừng: lượt chạy lại từ đầu, cùng seed nên cùng kết quả
    from db import Run, session
    with session() as s:
        run = s.get(Run, ids[0])
        run.status, run.owner, run.beat, run.summary = "running", "da-chet", time.time() - 3600, None
        s.commit()
    worker()
    again = look(ids)[0]
    assert (again.status, again.tries) == ("done", 2)
    assert again.summary["total_time"] == done[0].summary["total_time"]


def test_claim_recover_and_ownership(web):
    from db import Option, Run, session
    from runs import jobs, queue
    ids = order(web, 3)
    org, first = queue.claim("a")
    assert first == ids[0] and queue.claim("b")[1] == ids[1]
    assert queue.recover() == 0  # vừa nhận, còn sống
    with session() as s:
        s.get(Run, ids[0]).beat = 0
        s.get(Run, ids[1]).beat, s.get(Run, ids[1]).tries = 0, queue.TRIES
        s.commit()
    assert queue.recover() == 2
    a, b, c = look(ids)
    assert (a.status, b.status, c.status) == ("queued", "failed", "queued") and "thiếu RAM" in b.error
    # người giữ cũ tỉnh lại thì không ghi đè được
    assert queue.claim("c")[1] == ids[0]
    with pytest.raises(jobs.Canceled):
        jobs.save(org, ids[0], "a", status="done")
    jobs.save(org, ids[0], "c", sim_time=1)
    # lượt chạy dài nhường lượt vừa bấm
    with session() as s:
        s.get(Run, ids[2]).later = True
        s.commit()
    new = order_more(web)
    assert queue.claim("d")[1] == new and queue.claim("d")[1] == ids[2] and queue.claim("d") is None
    with session() as s:
        for i in [*ids, new]:
            s.get(Run, i).status = "canceled"
        s.commit()


def test_slow_child_is_not_taken_for_dead(web):
    """Tiến trình con mở quá lâu, chưa tự báo: người giữ báo thay, lượt không bị giao lần nữa."""
    from db import Run, session
    from runs import queue
    ids = order(web, 2)
    runner = queue.Runner(1)
    try:
        assert [queue.claim(runner.id)[1] for _ in ids] == ids
        with session() as s:
            for i in ids:
                s.get(Run, i).beat = 0
            s.commit()
        runner.report([ids[0]])
        assert queue.recover() == 1  # chỉ lượt không còn việc nào giữ mới về hàng đợi
        assert [r.status for r in look(ids)] == ["running", "queued"]
    finally:
        runner.stop()
        with session() as s:
            for i in ids:
                s.get(Run, i).status = "canceled"
            s.commit()


def order_more(web):
    with web() as c:
        login(c, "engineer")
        return start(c, {"spec": SMALL, "people": 4, "repeats": 1}).json()["runs"][0]["id"]


def test_run_made_by_another_core_is_refused(web):
    from db import Run, session
    ids = order(web)
    with session() as s:
        s.get(Run, ids[0]).engine_version = "loi-cu"
        s.commit()
    worker()
    run = look(ids)[0]
    assert run.status == "failed" and "Lõi mô phỏng đã đổi" in run.error


def test_broken_pool_is_replaced(web, monkeypatch):
    from concurrent.futures import Future
    from concurrent.futures.process import BrokenProcessPool

    from db import Run, session
    from runs import queue
    ids = order(web, 2)

    class Pool:
        """Lần đầu hỏng ngay lúc giao việc, lần hai sập giữa chừng, sau đó chạy bình thường."""
        made = 0

        def __init__(self):
            Pool.made += 1
            self.turn = Pool.made

        def submit(self, _, org, run_id, owner):
            if self.turn == 1:
                raise BrokenProcessPool
            done = Future()
            if self.turn == 2:
                done.set_exception(BrokenProcessPool())
                return done
            with session() as s:
                s.get(Run, run_id).status = "canceled"  # coi như chạy xong
                s.commit()
            done.set_result(None)
            return done

        def shutdown(self, **_):
            pass

    monkeypatch.setattr(queue.Runner, "fresh", lambda self: Pool())
    runner = queue.Runner(1)
    runner.loop(until_empty=True)
    runner.stop()
    assert Pool.made == 3 and [r.status for r in look(ids)] == ["canceled"] * 2


def test_child_leaves_when_parent_is_killed(tmp_path):
    """Cha bị tắt ngang (đóng cửa sổ, hết giờ) thì tiến trình con không được nằm lại giữ RAM."""
    code = """
import os, time
from concurrent.futures import ProcessPoolExecutor
from runs import jobs
if __name__ == "__main__":
    pool = ProcessPoolExecutor(1, initializer=jobs.start_worker)
    print(pool.submit(os.getpid).result(), flush=True)
    time.sleep(60)
"""
    backend, script = Path(__file__).parents[1], tmp_path / "parent.py"  # thư mục tạm: bài thử bị ngắt cũng không để lại rác
    script.write_text(code, encoding="utf-8")
    try:
        parent = subprocess.Popen([sys.executable, str(script)], cwd=backend, env=os.environ | {"PYTHONPATH": str(backend)}, stdout=subprocess.PIPE, text=True)
        child = int(parent.stdout.readline())
        assert running(child)
        parent.kill()
        parent.wait()
        end = time.time() + 15
        while running(child) and time.time() < end:
            time.sleep(0.2)
        assert not running(child)
    finally:
        script.unlink()

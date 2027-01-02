"""Diễn tập hàng đợi: bật API thật trên khán đài thử nhỏ, xếp 4 lượt, tắt ngang API khi lượt đầu đang chạy, xem các lượt còn lại có tự xong không.

Mọi thứ nằm trong thư mục tạm với database SQLite riêng, không đụng database đang dùng. Mỗi lúc một lượt nên nhẹ máy, máy rảnh thì hết khoảng nửa phút, máy bận thì vài phút.

Nhận: một thư mục tạm. Trả: Item đạt hay không đạt."""
import os
import secrets
import socket
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path

import httpx

from .sprint_rules import Item

HOME = Path(__file__).parents[1]
NAME = "Tắt API thì lượt vẫn xong, hàng đợi chạy đúng"
RUNS, PEOPLE = 4, 150
STAND = {"rows": 12, "aisles": 2, "seats_per_side": 5, "doors": 2}
ACCOUNT = """
import sys
from accounts.auth import Account, provision
from db import migrate, session
migrate()
with session() as s:
    provision(s, "initial", Account(email="thu@example.org", password=sys.stdin.read(), role="engineer"))
"""


def item(tmp: Path) -> Item:
    try:
        problems, found = drill(tmp)
    except (httpx.HTTPError, subprocess.SubprocessError, TimeoutError, RuntimeError) as e:
        return Item(NAME, False, f"diễn tập dừng giữa chừng: {type(e).__name__} {e}"[:300], "Code")
    return Item(NAME, not problems, "; ".join(problems) or found, "Code")


def from_ci(tested: dict | None) -> Item:
    """Kết quả của tests/test_sprint_drill.py trên GitHub, cho đúng code đang kiểm. Không chạy gì trên máy này."""
    jobs = {k: v for k, v in (tested or {}).get("jobs", {}).items() if k.startswith("backend")}
    said = list(dict.fromkeys((tested or {}).get("drill", [])))
    if not jobs or (not said and set(jobs.values()) == {"success"}):
        return Item(NAME, None, "chưa diễn tập cho đúng code này", "Code")
    return Item(NAME, set(jobs.values()) == {"success"}, f"{tested['where']}: " + ("; ".join(said) or "bài thử backend không đạt, chưa rõ diễn tập"), "Code")


def drill(tmp: Path) -> tuple[list[str], str]:
    env = {k: v for k, v in os.environ.items() if k not in ("DATABASE_URL", "GEMINI_API_KEY")} | {"EVAC_DATA": str(tmp), "EVAC_WORKERS": "0"}
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    password = secrets.token_urlsafe(16)
    subprocess.run([sys.executable, "-c", ACCOUNT], cwd=HOME, env=env, input=password, text=True, check=True, timeout=300, capture_output=True)
    quiet = {"cwd": HOME, "env": env, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    api = subprocess.Popen([sys.executable, "-m", "uvicorn", "api.main:app", "--port", str(port)], **quiet)
    worker = None
    try:
        ids = order(f"http://localhost:{port}", password)
        worker = subprocess.Popen([sys.executable, "worker.py", "--luot", "1", "--het-thi-tat"], **quiet)
        seen = watch(tmp, lambda now: "running" in now.values(), 300)
        api.kill()
        api.wait(20)
        killed_at = state(tmp)
        if not {"queued", "running"} & set(killed_at.values()):
            raise RuntimeError("các lượt xong trước khi kịp tắt API, diễn tập không có giá trị")
        seen += watch(tmp, lambda now: not {"queued", "running"} & set(now.values()), 600)
        worker.wait(120)
    finally:
        for p in (api, worker):
            if p and p.poll() is None:
                p.kill()
                p.wait(20)
    with closing(sqlite3.connect(tmp / "evac.db")) as s:
        done = s.execute("SELECT id, status, tries, remaining FROM runs").fetchall()
    return judge_drill(ids, seen, killed_at, done, alive(port))


def judge_drill(ids, seen, killed_at, done, api_alive) -> tuple[list[str], str]:
    """ids: các lượt theo thứ tự xếp. seen: trạng thái từng lúc. done: [(mã, trạng thái, số lần thử, người còn lại)]."""
    problems = []
    if api_alive:
        problems.append("API vẫn trả lời sau khi tắt")
    if bad := [r for r in done if r[1:] != ("done", 1, 0)]:
        problems.append(f"{len(bad)} trên {len(ids)} lượt không xong ngay lần đầu: {[r[1:] for r in bad]}")
    if {r[0] for r in done} != set(ids):
        problems.append("số lượt trong database khác số lượt đã xếp")
    if (most := max(list(now.values()).count("running") for now in seen)) > 1:
        problems.append(f"có lúc {most} lượt chạy cùng lúc, chỉ cho phép 1")
    first = [next((k for k, now in enumerate(seen) if now.get(i) in ("running", "done")), len(seen)) for i in ids]
    if first != sorted(first):
        problems.append("lượt xếp sau lại chạy trước")
    left = [s for s in killed_at.values() if s in ("queued", "running")]
    return problems, f"tắt ngang API khi {left.count('running')} lượt đang chạy, {left.count('queued')} lượt chờ: cả {len(ids)} lượt vẫn xong, đúng thứ tự, mỗi lúc 1 lượt"


def order(url: str, password: str) -> list[str]:
    with httpx.Client(base_url=f"{url}/api/v1/", timeout=30) as c:
        until = time.monotonic() + 300  # máy bận thì riêng việc mở API đã mất cả phút
        while True:
            try:
                r = c.post("auth/login", json={"email": "thu@example.org", "password": password}, headers={"x-csrf-token": "login"})
                break
            except httpx.TransportError:
                if time.monotonic() > until:
                    raise
                time.sleep(0.5)
        c.headers["x-csrf-token"] = r.raise_for_status().json()["csrf"]

        def post(path, body=None):
            return c.post(path, json=body).raise_for_status().json()
        venue = post("venues", {"name": "Sân thử"})["id"]
        stand = post(f"venues/{venue}/stands", {"name": "Thử"})["id"]
        version = post(f"stands/{stand}/versions", STAND)["id"]
        post(f"stand-versions/{version}/confirm")
        scenario = post(f"stand-versions/{version}/scenarios", {"name": "Diễn tập", "people": PEOPLE, "blocked": []})["id"]
        runs = post(f"scenarios/{scenario}/runs", {"mode": "nearest", "repeats": RUNS, "plan": None})["runs"]
        return [r["id"] for r in sorted(runs, key=lambda r: r["seed"])]


def state(tmp: Path) -> dict[str, str]:
    with closing(sqlite3.connect(tmp / "evac.db", timeout=30)) as s:
        return dict(s.execute("SELECT id, status FROM runs").fetchall())


def watch(tmp: Path, enough, seconds: float) -> list[dict]:
    seen, until = [], time.monotonic() + seconds
    while True:
        seen.append(state(tmp))
        if enough(seen[-1]):
            return seen
        if time.monotonic() > until:
            raise TimeoutError(f"quá {seconds:.0f} giây, trạng thái các lượt: {list(seen[-1].values())}")
        time.sleep(0.1)


def alive(port: int) -> bool:
    try:
        httpx.get(f"http://localhost:{port}/api/v1/queue", timeout=3)
        return True
    except httpx.TransportError:
        return False

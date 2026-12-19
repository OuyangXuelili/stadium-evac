import importlib
import os
import sqlite3
import subprocess
import sys
import time

import pytest
from fastapi.testclient import TestClient

SMALL = {"rows": 2, "aisles": 2, "seats_per_side": 2, "doors": 2}


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    with pytest.MonkeyPatch.context() as m:
        m.setenv("EVAC_DATA", str(tmp_path_factory.mktemp("data")))  # tien trinh con cung doc bien nay
        m.delenv("DATABASE_URL", raising=False)
        main = importlib.import_module("api.main")
        with TestClient(main.app) as c:
            yield c


def wait(client, option_id):
    for _ in range(240):
        option = client.get(f"/api/options/{option_id}").json()
        if not {"queued", "running"} & {r["status"] for r in option["runs"]}:
            return option
        time.sleep(0.5)
    raise AssertionError("Qua lau")


def test_layout(client):
    r = client.post("/api/layout", json={"spec": SMALL, "blocked": ["1"]}).json()
    assert len(r["seats"]) == 16 and set(r["suggested"].values()) == {"2"}


def test_option_from_request_to_frames(client):
    r = client.post("/api/options", json={
        "spec": SMALL, "blocked": ["1"], "mode": "plan", "people": 10, "repeats": 2})
    assert r.status_code == 202
    option = wait(client, r.json()["id"])
    assert option["created"].endswith(("Z", "+00:00"))
    assert [(r["seed"], r["status"], r["error"]) for r in option["runs"]] == [(1, "done", None), (2, "done", None)]
    times = [r["summary"]["total_time"] for r in option["runs"]]
    total = option["stats"]["total_time"]
    assert times[0] != times[1]
    assert option["stats"]["count"] == 2 and total["min"] == min(times) and total["max"] == max(times)
    assert total["mean"] == pytest.approx(sum(times) / 2)
    assert option["runs"][0]["summary"]["used"] == {"2": 10}
    frames = client.get(f"/api/runs/{option['runs'][0]['id']}/frames").json()
    assert frames["fps"] == 2.5 and len(frames["frames"][0]) == 10
    assert client.get("/api/options").json()[0]["id"] == option["id"]


def test_cancel_keeps_state_and_frees_the_queue(client):
    big = client.post("/api/options", json={"repeats": 4}).json()["id"]
    after = client.post(f"/api/options/{big}/cancel").json()
    assert {r["status"] for r in after["runs"]} == {"canceled"} and after["stats"] is None
    small = client.post("/api/options", json={"spec": SMALL, "people": 4, "repeats": 1}).json()["id"]
    assert wait(client, small)["stats"]["count"] == 1
    assert {r["status"] for r in client.get(f"/api/options/{big}").json()["runs"]} == {"canceled"}


def test_stuck_runs_are_not_averaged(client):
    from api.main import stats
    base = {"half_time": 1, "mean_wait": 1, "peak_density": 1}
    runs = [{"status": "done", "summary": base | {"total_time": t, "remaining": left}}
            for t, left in ((100, 0), (900, 3))]
    s = stats(runs)
    assert s["count"] == 1 and s["stuck"] == 1 and s["total_time"]["mean"] == 100
    assert stats(runs[1:])["total_time"] is None


def test_old_database_is_converted(tmp_path):
    db = tmp_path / "evac.db"
    with sqlite3.connect(db) as c:
        c.execute("CREATE TABLE runs (id VARCHAR(32) PRIMARY KEY, created DATETIME, status VARCHAR(10), request JSON,"
                  " people INTEGER, remaining INTEGER, sim_time FLOAT, summary JSON, error VARCHAR(500))")
        c.execute("INSERT INTO runs VALUES ('a', '2026-12-19 06:48:11.000000', 'done', '{\"mode\": \"plan\", \"seed\": 7}',"
                  " 240, 0, 92, '{\"total_time\": 92}', NULL)")
    c.close()
    env = os.environ | {"EVAC_DATA": str(tmp_path)}
    env.pop("DATABASE_URL", None)
    for _ in range(2):  # chay lai lan hai khong duoc hong
        subprocess.run([sys.executable, "-c", "from api.db import migrate; migrate()"], env=env, check=True)
    c = sqlite3.connect(db)
    assert c.execute("SELECT id, request, people FROM options").fetchall() == [("a", '{"mode": "plan"}', 240)]
    assert c.execute("SELECT id, option_id, seed, status, summary FROM runs").fetchall() == [
        ("a", "a", 7, "done", '{"total_time": 92}')]
    c.close()


@pytest.mark.parametrize("body", [
    {"spec": SMALL, "blocked": ["1", "2"]},  # khong con cua nao
    {"spec": SMALL, "blocked": ["9"]},
    {"spec": SMALL, "repeats": 21},
    {"spec": SMALL, "people": 17},  # nhieu hon so ghe
    {"spec": {"rows": 40, "aisles": 12, "seats_per_side": 14}},  # qua 5.000 cho
    {"spec": SMALL, "blocked": ["1"], "mode": "plan", "plan": {"1-duoi": "1"}},
    {"spec": SMALL, "mode": "plan", "plan": {"khong-co": "1"}},
])
def test_bad_input_is_rejected(client, body):
    assert client.post("/api/options", json=body).status_code == 422


def test_unknown_ids(client):
    assert client.get("/api/options/khong-co").status_code == 404
    assert client.post("/api/options/khong-co/cancel").status_code == 404
    assert client.get("/api/runs/khong-co/frames").status_code == 404

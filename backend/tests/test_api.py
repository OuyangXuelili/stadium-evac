import importlib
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


def wait(client, run_id):
    for _ in range(240):
        run = client.get(f"/api/runs/{run_id}").json()
        if run["status"] in ("done", "failed"):
            return run
        time.sleep(0.5)
    raise AssertionError("Qua lau")


def test_layout(client):
    r = client.post("/api/layout", json={"spec": SMALL, "blocked": ["1"]}).json()
    assert len(r["seats"]) == 16 and set(r["suggested"].values()) == {"2"}


def test_run_from_request_to_frames(client):
    r = client.post("/api/runs", json={"spec": SMALL, "blocked": ["1"], "mode": "plan", "people": 10})
    assert r.status_code == 202
    run = wait(client, r.json()["id"])
    assert run["created"].endswith(("Z", "+00:00"))
    assert run["status"] == "done", run["error"]
    assert run["summary"]["evacuated"] == 10 and run["summary"]["used"] == {"2": 10}
    frames = client.get(f"/api/runs/{run['id']}/frames").json()
    assert frames["fps"] == 2.5 and len(frames["frames"][0]) == 10
    assert client.get("/api/runs").json()[0]["id"] == run["id"]


@pytest.mark.parametrize("body", [
    {"spec": SMALL, "blocked": ["1", "2"]},  # khong con cua nao
    {"spec": SMALL, "blocked": ["9"]},
    {"spec": SMALL, "people": 17},  # nhieu hon so ghe
    {"spec": {"rows": 40, "aisles": 12, "seats_per_side": 14}},  # qua 5.000 cho
    {"spec": SMALL, "blocked": ["1"], "mode": "plan", "plan": {"1-duoi": "1"}},
    {"spec": SMALL, "mode": "plan", "plan": {"khong-co": "1"}},
])
def test_bad_input_is_rejected(client, body):
    assert client.post("/api/runs", json=body).status_code == 422


def test_unknown_run(client):
    assert client.get("/api/runs/khong-co").status_code == 404

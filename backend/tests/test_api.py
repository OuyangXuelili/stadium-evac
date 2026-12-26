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
def client():
    main = importlib.import_module("api.main")  # noi luu du lieu tam: xem conftest.py
    with TestClient(main.app, base_url="http://localhost/api/v1/") as c:
        from db import User, session
        from services.auth import Account, provision
        with session() as s:
            for role in ("admin", "engineer", "viewer", "reviewer"):
                if not s.query(User).filter_by(email=credentials(role)["email"]).count():  # file khac co the da tao truoc
                    provision(s, "initial", Account(**credentials(role), role=role))
        yield c


def credentials(role):
    return {"email": role + "@example.org", "password": "test-only-" + role}


def login(client, role):
    r = client.post("auth/login", json=credentials(role), headers={"x-csrf-token": "login"})
    assert r.status_code == 200, r.text
    client.headers["x-csrf-token"] = r.json()["csrf"]
    return r


@pytest.fixture(autouse=True)
def engineer(client):
    login(client, "engineer")


def setup(client, body):
    venue = client.post("venues", json={"name": "Sân A"}).json()["id"]
    stand = client.post(f"venues/{venue}/stands", json={"name": "B"}).json()["id"]
    version = client.post(f"stands/{stand}/versions", json=body.get("spec", SMALL))
    if not version.is_success:
        return version
    key = version.json()["id"]
    client.post(f"stand-versions/{key}/confirm").raise_for_status()
    return client.post(f"stand-versions/{key}/scenarios", json={
        "name": "Diễn tập", "people": body.get("people"), "blocked": body.get("blocked", [])})


def start(client, body):
    scenario = setup(client, body)
    if not scenario.is_success:
        return scenario
    return client.post(f"scenarios/{scenario.json()['id']}/runs", json={
        "mode": body.get("mode", "nearest"), "repeats": body.get("repeats", 3), "plan": body.get("plan")})


def wait(client, option_id):
    for _ in range(240):
        option = client.get(f"options/{option_id}").json()
        if not {"queued", "running"} & {r["status"] for r in option["runs"]}:
            return option
        time.sleep(0.5)
    raise AssertionError("Qua lau")


def test_layout(client):
    r = client.post("layout", json={"spec": SMALL, "blocked": ["1"]}).json()
    assert len(r["seats"]) == 16 and set(r["suggested"].values()) == {"2"}


def test_option_from_request_to_frames(client):
    r = start(client, {
        "spec": SMALL, "blocked": ["1"], "mode": "plan", "people": 10, "repeats": 2})
    assert r.status_code == 202
    option = wait(client, r.json()["id"])
    assert option["created"].endswith(("Z", "+00:00"))
    assert [(r["seed"], r["status"], r["error"]) for r in option["runs"]] == [(1, "done", None), (2, "done", None)]
    assert client.post(f"options/{option['id']}/submit").status_code == 409
    times = [r["summary"]["total_time"] for r in option["runs"]]
    total = option["stats"]["total_time"]
    assert times[0] != times[1]
    assert option["stats"]["count"] == 2 and total["min"] == min(times) and total["max"] == max(times)
    assert total["mean"] == pytest.approx(sum(times) / 2)
    assert option["runs"][0]["summary"]["used"] == {"2": 10}
    frames = client.get(f"runs/{option['runs'][0]['id']}/frames").json()
    assert frames["fps"] == 2.5 and len(frames["frames"][0]) == 10
    assert client.get(f"scenarios/{option['scenario_id']}/comparison").json()[0]["id"] == option["id"]


def test_cancel_keeps_state_and_frees_the_queue(client):
    big = start(client, {"repeats": 4}).json()["id"]
    after = client.post(f"options/{big}/cancel").json()
    assert {r["status"] for r in after["runs"]} == {"canceled"} and after["stats"] is None
    from db import AuditLog, session
    from sqlalchemy import select
    with session() as s:
        assert s.scalar(select(AuditLog.id).where(AuditLog.action == "cancel", AuditLog.target == big))
    small = start(client, {"spec": SMALL, "people": 4, "repeats": 1}).json()["id"]
    assert wait(client, small)["stats"]["count"] == 1
    assert {r["status"] for r in client.get(f"options/{big}").json()["runs"]} == {"canceled"}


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
        subprocess.run([sys.executable, "-c", "from db import migrate; migrate()"], env=env, check=True)
    c = sqlite3.connect(db)
    assert c.execute("SELECT id, request, people FROM options").fetchall() == [("a", '{"mode": "plan"}', 240)]
    assert c.execute("SELECT id, option_id, seed, status, summary FROM runs").fetchall() == [
        ("a", "a", 7, "done", '{"total_time": 92}')]
    c.close()


@pytest.mark.parametrize("body", [
    {"spec": SMALL, "blocked": ["1", "2"]},  # khong con cua nao
    {"spec": SMALL, "blocked": ["9"]},
    {"spec": SMALL, "repeats": 66},
    {"spec": SMALL, "people": 17},  # nhieu hon so ghe
    {"spec": {"rows": 40, "aisles": 12, "seats_per_side": 14}},  # qua 5.000 cho
    {"spec": SMALL, "blocked": ["1"], "mode": "plan", "plan": {"1-duoi": "1"}},
    {"spec": SMALL, "mode": "plan", "plan": {"khong-co": "1"}},
])
def test_bad_input_is_rejected(client, body):
    assert start(client, body).status_code == 422


def test_unknown_ids(client):
    assert client.get("options/khong-co").status_code == 404
    assert client.post("options/khong-co/cancel").status_code == 404
    assert client.get("runs/khong-co/frames").status_code == 404

@pytest.mark.parametrize("role", ["engineer", "reviewer", "viewer", "admin"])
def test_permissions(client, role):
    login(client, role)
    assert client.get("members").status_code == (200 if role == "admin" else 403)
    assert client.post("venues", json={"name": "A"}).status_code == (200 if role == "engineer" else 403)
    assert client.get("venues").status_code == 200


def test_auth(client):
    from db import LoginSession, User, session
    from services.auth import digest
    from sqlalchemy import select
    response = login(client, "admin")
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    token = client.cookies["session"]
    with session() as s:
        assert s.get(LoginSession, digest(token)) and not s.get(LoginSession, token)
        assert s.scalar(select(User.password_hash)).startswith("$argon2id$")
    assert client.post("auth/logout", headers={"x-csrf-token": "wrong"}).status_code == 403
    assert client.post("members", json=credentials("new") | {"role": "viewer"}).is_success
    client.post("auth/logout").raise_for_status()
    assert client.get("venues").status_code == 401
    for i in range(6):
        response = client.post("auth/login", headers={"x-csrf-token": "login"},
                               json=credentials("new") | {"password": "wrong"})
        assert response.status_code == (401 if i < 5 else 429)


def test_workflow(client, monkeypatch):
    from services import approvals
    monkeypatch.setattr(approvals, "MIN_RUNS", 3)
    from sqlalchemy import select
    from db import AuditLog, Organization, Run, session
    from services.auth import Account, provision
    author = client.get("auth/me").json()["member_id"]
    option = wait(client, start(client, {"mode": "plan", "people": 8}).json()["id"])
    assert option["stats"]["count"] == 3
    path = "options/" + option["id"]
    scenario = "scenarios/" + option["scenario_id"]
    version = client.get(scenario).json()["version"]
    stand = "stands/" + version["stand_id"]
    vpath = "stand-versions/" + version["id"]
    assert client.patch(vpath, json=SMALL).status_code == 409
    assert client.post(vpath + "/confirm").status_code == 409
    run = "runs/" + option["runs"][0]["id"]
    with session() as s:
        item = s.get(Run, option["runs"][0]["id"])
        item.remaining = 1
        s.commit()
        assert client.post(path + "/submit").status_code == 409
        item.remaining = 0
        s.commit()
    assert client.post(path + "/submit").json()["approval"]["status"] == "pending"
    assert client.post(path + "/approve").status_code == 403
    login(client, "admin")
    client.patch("members/" + author, json={"role": "reviewer"}).raise_for_status()
    login(client, "engineer")
    assert client.post(path + "/approve").status_code == 403
    login(client, "admin")
    client.patch("members/" + author, json={"role": "engineer"}).raise_for_status()
    assert client.post(path + "/approve").status_code == 403
    login(client, "viewer")
    assert client.get(path).json()["request"]["plan"] is None
    assert client.post(path + "/approve").status_code == 403
    login(client, "reviewer")
    assert client.post(path + "/reject", json={"reason": "  "}).status_code == 422
    assert client.post(path + "/reject", json={"reason": "Xem lại"}).json()["approval"]["reason"] == "Xem lại"
    login(client, "engineer")
    client.post(path + "/submit").raise_for_status()
    login(client, "reviewer")
    assert client.post(path + "/approve").json()["approval"]["status"] == "approved"
    assert client.post(path + "/reject", json={"reason": "A"}).status_code == 409
    login(client, "engineer")
    assert client.post(path + "/cancel").status_code == 409
    assert client.post(path + "/submit").status_code == 409
    new = "stand-versions/" + client.post(stand + "/versions", json=SMALL).json()["id"]
    assert client.post(new + "/scenarios", json={"name": "B"}).status_code == 409
    assert client.patch(new, json=SMALL).is_success
    assert not client.get(path).json()["stale"]
    client.post(new + "/confirm").raise_for_status()
    assert client.get(path).json()["stale"]
    assert client.post(scenario + "/runs", json={"mode": "plan"}).status_code == 409
    with session() as s:
        assert {"login", "confirm", "run", "submit", "reject", "approve"} <= set(s.scalars(select(AuditLog.action)))
        s.add(Organization(id="other", name="B"))
        s.flush()
        provision(s, "other", Account(**credentials("other"), role="engineer"))
    login(client, "other")
    for url in [stand, vpath, scenario, scenario + "/comparison", path, run, run + "/frames"]:
        assert client.get(url).status_code == 404
    for url in [path + "/cancel", path + "/approve", new + "/confirm"]:
        assert client.post(url).status_code == 404
    assert client.get("venues").json() == client.get("approvals").json() == []


def test_upgrade_0001(tmp_path, monkeypatch):
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, text
    import db
    from services.workflow import Workflow
    engine = create_engine(f"sqlite:///{tmp_path.as_posix()}/old.db")
    monkeypatch.setattr(db, "engine", engine)
    config = Config()
    config.set_main_option("script_location", "db/migrations")
    command.upgrade(config, "0001")
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO options VALUES ('x', '2026-12-01', :data, 8)"),
                     {"data": '{"mode":"nearest","blocked":[]}'})
        conn.execute(text("INSERT INTO runs VALUES ('y','x',1,'done',0,9,:data,NULL)"),
                     {"data": '{"remaining":0,"total_time":9}'})
    db.migrate()
    with db.session() as s:
        archive = Workflow(s, db.Member(organization_id="initial", role="engineer")).options()
        assert archive[0]["runs"][0]["id"] == "y"
        assert archive[0]["stats"]["total_time"]["mean"] == 9
        assert Workflow(s, db.Member(organization_id="other", role="viewer")).options() == []
    engine.dispose()


def test_first_admin(tmp_path, monkeypatch):
    from sqlalchemy import create_engine, select
    import db
    from api import admin
    engine = create_engine(f"sqlite:///{tmp_path.as_posix()}/fresh.db")
    monkeypatch.setattr(db, "engine", engine)
    monkeypatch.setattr(sys, "argv", ["api.admin", "create-admin"])
    monkeypatch.setattr("builtins.input", lambda _: "first@example.org")
    monkeypatch.setattr(admin, "getpass", lambda _: credentials("first")["password"])
    admin.main()
    with db.session() as s:
        assert s.scalar(select(db.Member.role)) == "admin"
    with pytest.raises(SystemExit):
        admin.main()
    engine.dispose()


def test_secure_cookie_and_missing_csrf(client):
    assert client.post("auth/login", json=credentials("engineer")).status_code == 403
    response = client.post("https://stadium.example.org/api/v1/auth/login",
                           json=credentials("engineer"), headers={"x-csrf-token": "login"})
    assert "secure" in response.headers["set-cookie"].lower()
    assert client.post("venues", json={"name": "A"}, headers={"x-csrf-token": ""}).status_code == 403


def test_drawing_to_result(client, tmp_path, monkeypatch):
    from scripts import make_dxf
    monkeypatch.setattr(make_dxf, "OUT", tmp_path / "a.dxf")
    make_dxf.main()
    data = (tmp_path / "a.dxf").read_bytes()
    r = client.post("drawings", files={"file": ("khu-b.dxf", data)}).json()
    assert r["error"] is None and r["unit"] == "mm" and len(r["drawing"]["seats"]) == 432
    wrong = client.post("drawings", files={"file": ("a.dxf", data)}, data={"unit": "m"}).json()
    assert wrong["drawing"] is None and "đơn vị" in wrong["error"] and wrong["layers"]
    option = start(client, {"spec": r["drawing"], "people": 20, "blocked": ["1"], "mode": "plan", "repeats": 1}).json()
    done = wait(client, option["id"])
    assert done["stats"]["stuck"] == 0 and done["stats"]["half_time"] <= done["stats"]["t95"] <= done["stats"]["total_time"]["mean"]


def test_drawing_is_checked(client):
    assert client.post("drawings", files={"file": ("a.dwg", b"AC1032" + bytes(9))}).status_code == 422
    broken = {"concourse": [[0, 0], [9, 0], [9, -4], [0, -4]], "aisles": [[4, 5.2, 3]], "seats": [[3, 9]], "doors": [[4, 5]]}
    r = client.post("layout", json={"spec": broken, "blocked": []})
    assert r.status_code == 422 and "ghế" in r.json()["detail"]
    login(client, "viewer")
    assert client.post("drawings", files={"file": ("a.dxf", b"x")}).status_code == 403


def test_extend_runs_until_there_is_a_conclusion(client):
    option = wait(client, start(client, {"mode": "plan", "people": 8}).json()["id"])
    assert option["verdict"]["state"] == "few" and option["verdict"]["checks"]
    path = "options/" + option["id"]
    more = client.post(path + "/extend")
    assert more.status_code == 202, more.text
    done = wait(client, option["id"])
    assert [r["seed"] for r in done["runs"]] == list(range(1, len(done["runs"]) + 1)) and len(done["runs"]) >= 10
    assert done["verdict"]["state"] in ("done", "unsure") and done["stats"]["hotspots"] is not None
    if done["verdict"]["state"] == "done":
        assert client.post(path + "/extend").status_code == 409  # đã đủ, không chạy phí
    login(client, "viewer")
    assert client.post(path + "/extend").status_code == 403



def test_runs_of_an_older_engine_are_never_mixed(client):
    from sqlalchemy import update
    from db import Run, session
    option = wait(client, start(client, {"mode": "plan", "people": 8}).json()["id"])
    path = "options/" + option["id"]
    assert not option["old_core"]
    with session() as s:
        s.execute(update(Run).where(Run.id == option["runs"][0]["id"]).values(engine_version="cũ"))
        s.commit()
    assert wait(client, option["id"])["old_core"]
    assert client.post(path + "/extend").status_code == 409

def test_live_camera_feed(client):
    key = setup(client, {"people": 8}).json()["id"]
    path = f"scenarios/{key}/live"
    assert client.get(path).json() is None
    assert client.post(path, json={"at": 20, "out": {"1": 3}}).json()["out"] == {"1": 3}
    assert client.get(path).json()["at"] == 20 and client.get(path).json()["age"] < 60
    assert client.post(path, json={"at": 20, "out": {"99": 3}}).status_code == 422
    assert client.post(path, json={"at": 20, "out": {"1": -1}}).status_code == 422
    login(client, "viewer")
    assert client.get(path).is_success and client.post(path, json={"at": 1, "out": {}}).status_code == 403

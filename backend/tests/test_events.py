"""Su kien cua tung ve theo gio: ai dang o ghe luc su co, va danh sach dua vao engine."""
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path
from uuid import uuid4

import pytest

import db
from audience import dataset, headcount as counting

from .test_api import client, engineer, login  # noqa: F401
from .test_product import product, stand, table  # noqa: F401

KINDS = ("tickets", "gate", "camera", "events")


def test_bad_events_are_reported(stand):  # noqa: F811
    ticket = table("tickets", "A,1,1,1,adult,,", "B,1,1,2,adult,,")
    events = table("events", "A,seat_enter,17:50", "A,face_scan,18:00", "A,seat_enter,18:05", "A,seat_enter,18:06", "A,seat_leave,18:06", "B,seat_leave,18:10",
                   "B,ngu,18:00", "B,ticket_scan,25:00", "A,face_scan,18:00")
    with pytest.raises(counting.Rejected) as e:
        counting.count(stand, ticket, table("gate", "B,C1,18:01"), None, None, events)
    # 2: ngoi truoc khi vao san; 4, 5: hai lan vao ghe; 6: cung phut voi dong 5; 7: chua ngoi da roi; 8, 9: sai chu, sai gio; 10: lap
    assert {i["line"] for i in e.value.issues} >= {2, 5, 7, 8, 9, 10} and {i["file"] for i in e.value.issues} == {"events"}


def test_face_scan_alone_counts_as_inside(stand):  # noqa: F811
    ticket = table("tickets", "A,1,1,1,adult,,", "B,1,1,2,adult,,")
    found = counting.count(stand, ticket, None, None, None, table("events", "A,face_scan,18:00", "X,ticket_scan,18:00"))
    assert found["scanned"] == 1 and any("1 mã trong file sự kiện" in n for n in found["notes"])


def test_sample_events(stand):  # noqa: F811
    files = counting.sample(stand)
    found = counting.count(stand, *(files[k] for k in ("tickets", "gate", "camera")), None, files["events"])
    assert found["sold"] == 87 and found["scanned"] == 84  # them su kien khong lam doi ba file cu
    by = {t["number"]: t for t in found["tickets"]}
    seat = lambda t: [e for e in t["events"] if e[1] in ("seat_enter", "seat_leave")]  # noqa: E731
    assert all(seat(t) for t in by.values() if t["scanned"]) and not any(t["events"] for t in by.values() if not t["scanned"])
    pairs = [(t, by[t["mate"]]) for t in by.values() if t["mate"] is not None and t["scanned"] and by[t["mate"]]["scanned"]]
    assert pairs and all(seat(a) == seat(b) for a, b in pairs)


def test_incident_time_changes_the_audience(client, product):  # noqa: F811
    login(client, "engineer")
    files = {k: client.get(f"headcounts/sample/{k}.csv").content for k in KINDS}
    assert client.post("headcounts/check", files=files).json()["ok"]
    head = client.post("headcounts", data={"name": "Trận", "source": "files"}, files=files).json()
    assert head["events"][0] >= 18 * 60
    seen = {}
    for at in ("17:00", "18:40", "20:00", "20:20"):
        rows = client.get(f"headcounts/{head['id']}/at/{at}").json()["rows"]
        assert sum(r["people"] for r in rows) == 87  # luc nao cong lai cung du so ve
        seen[at] = Counter()
        for r in rows:
            seen[at][r["status"]] += r["people"]
    assert seen["17:00"] == {"not_entered": 87} and seen["20:00"] == {"in_seat": 84, "not_entered": 3}
    assert 0 < seen["18:40"]["in_seat"] < 84 and seen["20:20"]["left_seat"] > 0
    assert client.post(f"headcounts/{head['id']}/snapshot", json={"at": "17:00", "name": "Sớm"}).status_code == 422
    assert client.get(f"headcounts/{head['id']}/at/48:00").status_code == 422
    lists = {}
    for at in ("18:40", "20:20"):
        now = client.post(f"headcounts/{head['id']}/snapshot", json={"at": at, "name": "Lúc " + at}).json()
        assert now["total"] == seen[at]["in_seat"] == sum(now["groups"].values()) and now["origin_id"] == head["id"]
        with db.session() as s:
            lists[at] = dataset.people(s, now["id"])
        seats = {p["seat"]: p for p in lists[at]}
        assert len(seats) == now["total"] and all(p["mate"] in seats for p in lists[at] if p["group"] == "child")
        scenario = client.post(f"stand-versions/{product['version_id']}/scenarios", json={
            "name": "Sự cố " + uuid4().hex[:4], "blocked": [], "headcount_id": now["id"]}).json()
        packed = client.get(f"scenarios/{scenario['id']}/engine-input").json()
        assert len(packed["audience"]) + len(packed["waiting"]) == now["total"]
    assert lists["18:40"] != lists["20:20"]
    plain = client.post("headcounts", data={"name": "Kín", "source": "full"}).json()
    assert client.get(f"headcounts/{plain['id']}/at/20:00").status_code == 409
    login(client, "viewer")
    assert client.post(f"headcounts/{head['id']}/snapshot", json={"at": "20:00", "name": "A"}).status_code == 403


DOWN_UP = """
from alembic import command
from sqlalchemy import inspect
import db
config = db.Config()
config.set_main_option("script_location", str(db.Path(db.__file__).parent / "migrations"))
for step, to, there in ((command.upgrade, "head", True), (command.downgrade, "0006_queue", False), (command.upgrade, "head", True)):
    step(config, to)
    look = inspect(db.engine)
    assert look.has_table("ticket_event") == there and ("at" in {c["name"] for c in look.get_columns("headcount")}) == there
"""


def test_migration_goes_down_and_up(tmp_path):
    env = {k: v for k, v in os.environ.items() if k != "DATABASE_URL"} | {"EVAC_DATA": str(tmp_path)}
    subprocess.run([sys.executable, "-c", DOWN_UP], env=env, cwd=Path(__file__).parents[1], check=True)

"""Luong du lieu: file -> kiem loi -> bang -> goi du lieu cho engine."""
import json
from time import time
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import delete, insert, select
from sqlalchemy.exc import IntegrityError

import db
from evac.audience import Person
from evac.layout.drawing import stand_from
from evac.simulate import run
from audience import dataset, headcount as counting
from scenarios.engine_input import EngineInput

from .test_api import client, engineer, login  # noqa: F401
from .test_product import product, stand, table  # noqa: F401
from .test_tunnels import tunnel_spec

AREAS = [{"name": "Xe lăn", "class": "wheelchair", "blocks": [1], "rows": [1, 1]}, {"name": "VIP", "class": "vip", "blocks": [1]},
         {"name": "Thường", "class": "standard", "blocks": [2, 3]}]


@pytest.fixture
def s(client):  # noqa: F811
    with db.session() as s:
        yield s
        s.rollback()


def new_version(s, areas=None):
    venue = db.Venue(organization_id="initial", name="S")
    s.add(venue)
    s.flush()
    item = db.Stand(organization_id="initial", venue_id=venue.id, name="K")
    s.add(item)
    s.flush()
    version = db.StandVersion(organization_id="initial", stand_id=item.id, spec=json.loads(json.dumps(tunnel_spec())),
                              created=time(), confirmed_at=time())
    s.add(version)
    s.flush()
    if areas is not None:
        dataset.fill_seats(s, version, areas)
    return version


def new_headcount(s, version, **more):
    author = s.scalar(select(db.User.id).limit(1))
    item = db.Headcount(organization_id="initial", version_id=version.id, author_id=author, name="A", source="files",
                        created=time(), notes=[], **more)
    s.add(item)
    s.flush()
    return item


def test_every_bad_line_is_reported(stand):  # noqa: F811
    classes = [r[1] for r in dataset.layout_of(db.StandVersion(spec=tunnel_spec()), AREAS)]
    head = ",".join((*counting.FILES["tickets"][1], "seat_class"))
    lines = [head, "A,1,2,1,adult,,,vip", "B,1,2,1,adult,,,vip", "A,2,1,1,adult,,,standard", "C,2,1,2,adult,,,vip",
             "D,99,1,1,adult,,,standard", "E,2,1,3,adult,,Z,standard"]
    with pytest.raises(counting.Rejected) as e:
        counting.count(stand, "\n".join(lines).encode(), table("gate", "A,C1,25:00"), table("camera", "19:30,9,1,0", "19:30,1,-1,0"), classes)
    assert [(i["file"], i["line"]) for i in e.value.issues] == [
        ("tickets", 3), ("tickets", 4), ("tickets", 5), ("tickets", 6), ("tickets", 7), ("gate", 2), ("camera", 2), ("camera", 3)]
    assert "dòng 2" in e.value.issues[0]["message"] and "3 lỗi khác" in e.value.detail


def test_areas(s):
    version = new_version(s, AREAS)
    found = dataset.seats(s, version.id)
    assert {r.seat_class for r in found} == {"vip", "standard", "wheelchair"} and len(found) == 90
    assert dataset.classes(s, version.id) == [r.seat_class for r in found]
    with pytest.raises(ValueError):
        dataset.seat_rows(version, AREAS[:2])


@pytest.mark.parametrize("wrong", ["sai_ghe", "trung_ghe", "sai_nhom"])
def test_database_refuses_bad_audience(s, wrong):
    if wrong == "sai_ghe" and db.engine.dialect.name == "sqlite":
        pytest.skip("SQLite không bật kiểm khóa ngoại")
    version = new_version(s, AREAS)
    item = new_headcount(s, version)
    row = {"headcount_id": item.id, "version_id": version.id, "seat": 1, "person_group": "adult", "mate": None, "origin": "ticket"}
    rows = {"sai_ghe": [row | {"seat": 5000}], "trung_ghe": [row, row], "sai_nhom": [row | {"person_group": "x"}]}[wrong]
    with pytest.raises(IntegrityError):
        s.execute(insert(db.Audience), rows)


def test_old_json_is_carried_over_once(s):
    version = new_version(s)
    settled = [{"seat": 4, "group": "child", "mate": 5}, {"seat": 5, "group": "adult", "mate": 4}]
    a = new_headcount(s, version, chosen="tickets", people=settled)
    b = new_headcount(s, version, people=[["0", {"seat": 7, "group": "adult", "mate": "1"}], ["1", {"seat": 8, "group": "child", "mate": "0"}]])
    assert dataset.prepare(s)["headcounts"] == 2 and dataset.prepare(s)["headcounts"] == 0
    assert dataset.people(s, a.id) == settled and a.people == settled
    assert [(t["seat"], t["mate"]) for t in dataset.tickets(s, b.id)] == [(7, 1), (8, 0)]


def test_contract_rejects_broken_input():
    p = {"group": "adult", "area": "A", "seat_class": "standard"}
    areas = [{"name": "A", "seat_class": "standard", "doors": [], "step_free": False}]
    base = {"spec": tunnel_spec(), "blocked": [], "people": 2, "areas": areas, "audience": [p | {"seat": 0, "mate": 1}, p | {"seat": 1, "mate": 0}]}
    good = EngineInput(**base)
    assert good.fingerprint() == EngineInput(**json.loads(good.model_dump_json())).fingerprint()
    assert good.fingerprint() != EngineInput(**base | {"blocked": ["1"]}).fingerprint()
    old = [base["audience"][0], base["audience"][1] | {"seat_class": "wheelchair"}]
    assert EngineInput(**base | {"audience": old}).fingerprint() == "445f3e5e85a2499ec19522056ddab5f2019b9a1b7d1faa0017d90e49300831f6"  # ma bam truoc khi doi ten hang ghe
    for change in ({"people": 3}, {"areas": []}, {"incident": {"aisle": 9, "row_from": 1, "row_to": 1}}, {"blocked": ["9"]}, {"blocked": ["1", "2", "3"]}, {"audience": [p | {"seat": 0}, p | {"seat": 0}]},
                   {"audience": [p | {"seat": 0}, p | {"seat": 900}]}, {"audience": [p | {"seat": 0, "mate": 1}, p | {"seat": 1}]}):
        with pytest.raises(ValidationError):
            EngineInput(**base | change)


def test_files_to_engine(client, product, tmp_path):  # noqa: F811
    """Tu ba file toi mot luot chay that, chi qua goi du lieu."""
    files = {k: client.get(f"headcounts/sample/{k}.csv").content for k in ("tickets", "gate", "camera")}
    checked = client.post("headcounts/check", files=files).json()
    assert checked["ok"] and checked["sold"] == 87
    wrong = client.post("headcounts/check", files=files | {"camera": table("camera", "19:30,8,1,0")}).json()
    assert not wrong["ok"] and wrong["issues"][0]["line"] == 2
    head = client.post("headcounts", data={"name": "Trận", "source": "files"}, files=files).json()
    with db.session() as s:
        assert len(s.scalars(select(db.SourceFile).where(db.SourceFile.headcount_id == head["id"])).all()) == 3
        assert len(dataset.tickets(s, head["id"])) == 87 and len(dataset.people(s, head["id"])) == head["total"]
    scenario = client.post(f"stand-versions/{product['version_id']}/scenarios", json={
        "name": "Gói " + uuid4().hex[:4], "blocked": ["1"], "headcount_id": head["id"]}).json()
    packed = client.get(f"scenarios/{scenario['id']}/engine-input").json()
    sha = packed.pop("sha256")
    again = EngineInput(**packed)
    assert again.fingerprint() == sha and packed["people"] == head["simulated"] == len(packed["audience"])
    job = again.for_engine()
    built = stand_from(job["spec"])
    result = run(built, [d for d in built.exits if d not in job["blocked"]], tmp_path / "a.sqlite",
                 audience=[Person(**p) for p in job["audience"]])
    assert result.evacuated == packed["people"] and result.remaining == 0
    option = client.post(f"scenarios/{scenario['id']}/runs", json={"mode": "nearest", "repeats": 1}).json()
    assert option["input_hash"] == sha
    client.post(f"options/{option['id']}/cancel")
    with db.session() as s:  # du lieu bi sua sau luc tao phuong an thi khong duoc chay tiep
        s.execute(delete(db.Audience).where(db.Audience.headcount_id == head["id"], db.Audience.mate.is_(None)))
        s.commit()
    assert client.get(f"scenarios/{scenario['id']}/engine-input").status_code in (409, 422)
    login(client, "viewer")
    assert client.get(f"scenarios/{scenario['id']}/engine-input").status_code == 403

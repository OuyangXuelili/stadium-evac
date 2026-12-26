"""Nhận: mặt bằng và vé giả định. Trả: kiểm tra kịch bản, kết luận và phiếu hỗ trợ."""
import json

import pytest

from evac.drawing import build_drawing
from services import headcount as counting
from services.simulation import verdict

from .test_api import client, engineer, login, wait  # noqa: F401
from .test_tunnels import tunnel_spec


@pytest.fixture(scope="module")
def product(client, tmp_path_factory):  # noqa: F811
    import ezdxf
    from scripts.load_stand import load
    spec, folder = tunnel_spec(), tmp_path_factory.mktemp("stand")
    doc = ezdxf.new(units=6)
    m = doc.modelspace()
    m.add_lwpolyline(spec["concourse"], close=True, dxfattribs={"layer": "HANH_LANG"})
    for left, right, top in spec["aisles"]:
        m.add_lwpolyline([(left, 0), (right, 0), (right, top), (left, top)], close=True, dxfattribs={"layer": "LOI_DI"})
    for x, y in spec["seats"]:
        m.add_point((x, y), dxfattribs={"layer": "GHE"})
    for left, right in spec["doors"]:
        m.add_line((left, -7), (right, -7), dxfattribs={"layer": "CUA"})
    doc.saveas(folder / "a.dxf")
    config = folder / "a.json"
    config.write_text(json.dumps({"venue": "Sân thử", "name": folder.name, "drawing": "a.dxf",
                                  "facts": {"limit": 300, "notes": []}}), encoding="utf-8")
    assert load(config)["new_version"] and not load(config)["new_version"]
    login(client, "engineer")
    return client.get("product").json()


@pytest.fixture(scope="module")
def stand():
    return build_drawing(tunnel_spec())


def table(kind, *lines):
    return "\n".join([",".join(counting.FILES[kind][1]), *lines]).encode()


def settle(stand, found):
    return counting.settle(stand, found["tickets"], found["camera"] if found["chosen"] == "camera" else None)


def test_sample_files_agree(stand):
    files = counting.sample(stand)
    found = counting.count(stand, files["tickets"], files["gate"], files["camera"])
    assert found["sold"] == 87 and found["scanned"] == 84 and found["camera"] == 83 and found["chosen"] == "camera"
    people = settle(stand, found)
    assert len(people) == 83
    seats = {p["seat"]: p for p in people}
    assert all(seats[p["mate"]]["mate"] == p["seat"] for p in people if p["mate"] is not None)


def test_large_gap_needs_a_person(stand):
    files = counting.sample(stand, wrong_camera=True)
    found = counting.count(stand, files["tickets"], files["gate"], files["camera"])
    assert found["chosen"] is None and found["gap"] < -0.05
    assert "V0" not in json.dumps(found["tickets"])  # khong giu ma ve


def test_missing_sources(stand):
    ticket = table("tickets", "A,1,1,1,nguoi_lon,,", "B,1,1,2,tre_em,,A", "C,1,1,3,nguoi_gia,xe_lan,")
    found = counting.count(stand, ticket, None, None)
    assert found["chosen"] == "tickets" and len(found["notes"]) == 2
    people = settle(stand, found)
    assert counting.group_sizes(people) == {"adult": 1, "child": 1, "wheelchair": 1}
    assert len(counting.walkers(people)) == 2
    found = counting.count(stand, ticket, table("gate", "A,C1,18:00", "A,C1,18:01", "X,C1,18:02"), None)
    assert found["scanned"] == 1 and len(found["notes"]) == 3


@pytest.mark.parametrize("line", [
    "A,9,1,1,nguoi_lon,,", "A,1,1,1,nguoi_la,,", "A,1,1,1,nguoi_lon,,Z", ",1,1,1,nguoi_lon,,", "A,mot,1,1,nguoi_lon,,"])
def test_bad_tickets(stand, line):
    with pytest.raises(Exception) as e:
        counting.count(stand, table("tickets", line), None, None)
    assert e.value.status_code == 422


def test_verdict():
    run = lambda t, left=0: {"status": "done", "summary": {"total_time": t, "remaining": left}}  # noqa: E731
    state = lambda runs, stuck=0: verdict(runs, {"stuck": stuck}, 480)["state"]  # noqa: E731
    assert state([run(400)] * 10) == "ok" and state([run(400)] * 9) == "few"
    assert state([run(400)] * 9 + [run(481)]) == "over"
    assert state([run(400)] * 9 + [run(300, 2)], 1) == "stuck"
    assert state([run(400), {"status": "queued", "summary": None}]) == "running"
    assert state([run(400), {"status": "canceled", "summary": None}]) == "failed"


def test_from_count_to_support_sheet(client, product):  # noqa: F811
    assert product["layout"]["tunnels"] and product["blocks"] == 3 and product["rows"] == 3
    assert client.get("headcounts/sample/tickets.csv").text.startswith("\ufeffma_ve")
    files = {"tickets": table("tickets", "A,1,1,1,nguoi_lon,,", "B,1,1,2,nguoi_lon,di_kem,A", "C,1,1,3,nguoi_gia,xe_lan,",
                              "D,2,1,1,nguoi_tre,,", "E,3,2,1,nguoi_lon,di_kem,"),
             "camera": table("camera", "19:30,1,3,0", "19:30,2,1,0")}
    head = client.post("headcounts", data={"name": "Trận thử", "source": "files"}, files=files).json()
    assert head["chosen"] is None and head["total"] is None
    path = f"stand-versions/{product['version_id']}/scenarios"
    body = {"name": "Chặn lối 1", "blocked": ["1"], "headcount_id": head["id"]}
    assert client.post(path, json=body).status_code == 409
    assert client.post(f"headcounts/{head['id']}/choose", json={"source": "tickets", "reason": " "}).status_code == 422
    head = client.post(f"headcounts/{head['id']}/choose", json={"source": "tickets", "reason": "Camera hỏng"}).json()
    assert head["total"] == 5 and head["simulated"] == 4
    scenario = client.post(path, json=body).json()
    assert scenario["people"] == 4
    page = client.get("scenarios/" + scenario["id"]).json()
    assert page["layout"]["seats"] == product["layout"]["seats"]  # vắng người thì khán đài vẫn đủ ghế
    assert len(page["layout"]["taken"]) == 4 and all(p in page["layout"]["seats"] for p in page["layout"]["taken"])
    assert sum(page["layout"]["zones"].values()) == 4 and page["layout"]["usual"]["1-trai-duoi"] == "2"
    runs = f"scenarios/{scenario['id']}/runs"
    assert client.post(runs, json={"mode": "reroute"}).status_code == 422
    crossed = page["layout"]["suggested"] | {"1-phai-duoi": "3", "2-trai-duoi": "2"}
    assert client.post(runs, json={"mode": "plan", "plan": crossed}).status_code == 422
    option = client.post(runs, json={"mode": "plan", "repeats": 1})
    assert option.status_code == 202, option.text
    done = wait(client, option.json()["id"])
    assert done["verdict"]["state"] == "few" and done["stats"]["groups"]["assisted"]["people"] == 2, done["runs"]
    sheet = client.get(f"options/{done['id']}/support").json()
    assert sheet["staff"] == 2 and sheet["outside"] == 1 and sheet["rows"][0]["need"] == "wheelchair"
    assert sheet["rows"][-1]["mate"] == [1, 1, 1] and sheet["rows"][-1]["exit"] == "2"
    assert client.post(f"options/{done['id']}/retry").status_code == 409
    assert [x["id"] for x in client.get("scenarios").json()] == [scenario["id"]]
    login(client, "viewer")
    assert client.get(f"options/{done['id']}/support").status_code == 403
    assert client.post("headcounts", data={"name": "A", "source": "full"}).status_code == 403


def test_full_house(client, product):  # noqa: F811
    head = client.post("headcounts", data={"name": "Kín ghế", "source": "full"}).json()
    assert head["total"] == head["simulated"] == 90 and "people" not in head
    assert client.post("headcounts", data={"name": "Mẫu", "source": "sample"}).json()["total"] == 83


def test_fallen_debris_and_leds(client, product):  # noqa: F811
    head = client.post("headcounts", data={"name": "Vật rơi", "source": "full"}).json()
    url, body = f"stand-versions/{product['version_id']}/scenarios", {"name": "Vật rơi lối 2", "headcount_id": head["id"]}
    assert client.post(url, json=body | {"incident": {"aisle": 9, "row_from": 1, "row_to": 1}}).status_code == 422
    plain = client.post(url, json=body).json()
    assert client.post(f"scenarios/{plain['id']}/runs", json={"mode": "led", "repeats": 1}).status_code == 422
    fallen = {"aisle": 2, "row_from": 2, "row_to": 2, "at": 15}
    key = client.post(url, json=body | {"incident": fallen}).json()["id"]
    # Bỏ side rỗng để giữ nguyên dữ liệu và mã băm của kịch bản cũ.
    assert client.get(f"scenarios/{key}").json()["scenario"]["incident"] == fallen
    done = wait(client, client.post(f"scenarios/{key}/runs", json={"mode": "led", "repeats": 1}).json()["id"])
    run = done["runs"][0]
    seen = run["summary"]["incident"]
    assert run["status"] == "done" and seen["led"] and seen["lit"] >= 30 and seen["leds"]
    assert run["remaining"] == seen["hit"] + seen["cut_off"]

    # vòng ngược: bản sao số đề xuất hướng đèn, người trực xác nhận, bộ điều khiển đèn mới đọc được
    here = {"run_id": run["id"], "at": 10, "aisle": 2, "row_from": 2, "row_to": 2}
    assert client.post(f"scenarios/{key}/leds/confirm").status_code == 409
    order = client.post(f"scenarios/{key}/leds", json=here).json()
    assert order["status"] == "proposed" and client.get(f"scenarios/{key}/leds").json() is None
    assert client.post(f"scenarios/{key}/leds/confirm").status_code == 200
    sent = client.get(f"scenarios/{key}/leds").json()
    assert all(lamp["to"] != 2 for lamp in sent["leds"] if lamp["shut"]) and sent["power"]["count"] == len(sent["leds"])


def test_library_is_prepared_once(client, product):  # noqa: F811
    from types import SimpleNamespace

    from sqlalchemy import select, update

    from db import Headcount, Run, User, session
    from scripts.library import LEVELS, order, situations
    from services.workflow import Workflow
    with session() as s:
        user = s.scalar(select(User).where(User.email == "engineer@example.org"))
        w = Workflow(s, SimpleNamespace(organization_id="initial", user_id=user.id, role="engineer"), product["stand"]["id"])
        first = [(level, shut, x.id, x.people) for level, shut, x in situations(w)]
        assert first == [(level, shut, x.id, x.people) for level, shut, x in situations(w)]
        seats = len(product["layout"]["seats"])
        assert len(first) == len(LEVELS) * (1 + len(product["layout"]["exits"]))
        assert {level: n for level, _, _, n in first} == {level: seats * level // 100 for level in LEVELS}
        scenario = next(x for _, _, x in situations(w))
        assert order(w, scenario, "nearest", 2) == 2 and order(w, scenario, "nearest", 2) == 0
        assert s.scalars(select(Run.later).where(Run.later)).all() == [True, True]
        s.rollback()  # không để hàng đợi của các bài khác chạy theo

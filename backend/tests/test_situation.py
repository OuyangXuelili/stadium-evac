"""Nhận: kịch bản và vé giả định. Trả: kiểm tra gói dữ liệu và kết quả từ engine."""
import hashlib
import json
from collections import Counter
from types import SimpleNamespace
from uuid import uuid4

import pytest

import db
from evac.audience import GROUPS
from evac.layout.drawing import stand_from
from evac.layout.zones import crossing, exit_choices
from audience import dataset, headcount as counting
from scenarios.engine_input import EngineInput
from stands.spec import Drawing
from scenarios.situation import Incident, Priority, lane_of, narrow, rank
from workflow import Workflow

from .test_api import client, engineer, login, wait  # noqa: F401
from .test_tunnels import tunnel_spec
from .test_wheelchair import bay_spec

# 3 loi bac, moi loi 30 ghe: khoi 1 la VIP co cua rieng, hang 1 khoi 3 la xe lan co loi phang
AREAS = [{"name": "VIP", "class": "vip", "blocks": [1], "doors": ["1"], "time_limit": 360},
         {"name": "Xe lăn", "class": "wheelchair", "blocks": [3], "rows": [1, 1], "doors": ["3"], "step_free": True},
         {"name": "Thường A", "class": "standard", "blocks": [2], "doors": ["2"]},
         {"name": "Thường B", "class": "standard", "blocks": [3], "doors": ["3"]}]
FIRE = {"aisle": 2, "row_from": 2, "row_to": 2, "at": 120}


def add_version(spec, areas=None):
    """Nap mot mat bang va dat lam khan dai dang dung, tra ve (ma ban, ma khan dai truoc do)."""
    from time import time
    with db.session() as s:
        venue = db.Venue(organization_id="initial", name="Sân")
        s.add(venue)
        s.flush()
        stand = db.Stand(organization_id="initial", venue_id=venue.id, name="Chia khu " + uuid4().hex[:4])
        s.add(stand)
        s.flush()
        v = db.StandVersion(organization_id="initial", stand_id=stand.id, spec=json.loads(json.dumps(spec)),
                            created=time(), confirmed_at=time())
        s.add(v)
        s.flush()
        dataset.fill_seats(s, v, areas)
        stand.current_id = v.id
        org = s.get(db.Organization, "initial")
        before, org.stand_id = org.stand_id, stand.id
        s.commit()
        return v.id, before


@pytest.fixture(scope="module")
def version(client):  # noqa: F811
    return add_version(tunnel_spec(), AREAS)[0]


def crowd(client, **groups):  # noqa: F811
    r = client.post("headcounts", data={"name": "A", "source": "mix", "groups": json.dumps(groups), "fill": True})
    assert r.status_code == 200, r.text
    return r.json()


def scenario(client, version, head, **more):  # noqa: F811
    return client.post(f"stand-versions/{version}/scenarios", json={"name": "KB " + uuid4().hex[:6], "headcount_id": head["id"], **more})


def pack(client, key, order=None):  # noqa: F811
    r = client.get(f"scenarios/{key}/engine-input", params={"order": order, "head_start": 30} if order else {})
    assert r.status_code == 200, r.text
    found = r.json()
    sha = found.pop("sha256")
    assert EngineInput(**found).fingerprint() == sha
    return found


def test_group_mix():
    stand = stand_from(tunnel_spec())
    classes = [r[1] for r in dataset.layout_of(db.StandVersion(spec=tunnel_spec()), AREAS)]
    people = counting.mix(stand, {"adult": 20, "young": 10, "older": 5, "child": 4})  # chia nhóm tuổi
    assert counting.group_sizes(people) == {"adult": 20, "young": 10, "older": 5, "child": 4}
    people = counting.mix(stand, {"assisted": 5, "wheelchair": 3}, True, classes)  # người cần đi kèm, xe lăn
    sizes, seat = counting.group_sizes(people), {p["seat"]: p for p in people}
    assert sizes["assisted"] == 5 and sizes["wheelchair"] == 3
    assert len(people) == classes.count("vip") + classes.count("standard") + 6
    for p in people:
        if p["group"] in ("child", "assisted", "wheelchair"):
            assert seat[p["mate"]]["group"] == "adult" and seat[p["mate"]]["mate"] == p["seat"]
        assert (classes[p["seat"]] == "wheelchair") == ("wheelchair" in (p["group"], (seat.get(p["mate"]) or {}).get("group")))
    for wrong in ({"adult": 1, "child": 2}, {"adult": 500}, {"la": 1}, {"adult": 2, "wheelchair": 1}):
        with pytest.raises(Exception) as e:
            counting.mix(stand, wrong)
        assert e.value.status_code == 422


def test_order_when_fire():
    stand = stand_from(tunnel_spec())
    classes = [r[1] for r in dataset.layout_of(db.StandVersion(spec=tunnel_spec()), AREAS)]
    people = [p | {"seat_class": classes[p["seat"]]} for p in counting.mix(stand, {"assisted": 5, "wheelchair": 3}, True, classes)]
    fire, near = Incident(**FIRE), Priority(order=[["nguy_hiem", "khuyet_tat"], ["vip"]], head_start=30)
    levels = dict(zip((p["seat"] for p in people), rank(stand, people, near, fire)))
    assert set(levels.values()) == {0, 1, 2}
    for p in people:
        # khoi co chay va nguoi kho di lai ra cung dot dau, ke ca khach thuong
        assert lane_of(stand, stand.seats[p["seat"]][0]) != 2 or levels[p["seat"]] == 0
        assert p["group"] not in ("assisted", "wheelchair") or levels[p["seat"]] == 0
        assert p["mate"] is None or levels[p["mate"]] == levels[p["seat"]]
        assert p["seat_class"] != "vip" or levels[p["seat"]] <= 1
    assert set(rank(stand, people, None, fire)) == {0}
    assert set(rank(stand, people, Priority(order=[["vip"]], head_start=30), None)) == {0, 1}
    with pytest.raises(ValueError):
        rank(stand, people, near, None)
    with pytest.raises(ValueError):  # ca khan gia cung mot muc thi khong con ai duoc uu tien
        rank(stand, [p for p in people if lane_of(stand, stand.seats[p["seat"]][0]) == 2], near, fire)
    assert Priority(head_start=1).order == [["nguy_hiem", "khuyet_tat"]]
    for wrong in ([["vip"], ["nguy_hiem"]], [["vip"], ["khuyet_tat"]], [["khuyet_tat"], ["nguy_hiem"]], [["vip", "khuyet_tat"]], [[]]):
        with pytest.raises(ValueError):
            Priority(order=wrong, head_start=30)
    with pytest.raises(ValueError):  # khong co so mac dinh vi chua co nguon
        Priority()


def test_partly_closed_door():
    spec = json.loads(json.dumps(tunnel_spec()))
    left, right = spec["doors"][1]
    found = narrow(spec, [{"door": "2", "width": 0.9, "side": "phai"}])
    assert found["doors"][1] == [right - 0.9, right] and spec["doors"][1] == [left, right] and found["seats"] == spec["seats"]
    assert stand_from(found).exits["2"].bounds[2] - stand_from(found).exits["2"].bounds[0] == pytest.approx(0.9)
    for wrong in ([{"door": "9", "width": 1, "side": "trai"}], [{"door": "2", "width": 9, "side": "trai"}]):
        with pytest.raises(ValueError):
            narrow(spec, wrong)


@pytest.mark.parametrize("name,groups,extra,orders", [
    ("Chia nhóm tuổi", {"child": 6}, {}, [None]),
    ("Đóng một cánh cửa", {"child": 6}, {"narrowed": [{"door": "2", "width": 0.9}]}, [None]),
    ("KB-03", {"wheelchair": 3}, {}, [None]),
    ("Người cần đi kèm", {"assisted": 5}, {}, [None]),
    ("KB-01", {"assisted": 1}, {}, [None]),
    ("KB-02", {"assisted": 1}, {"blocked": ["1"]}, [None]),
    ("KB-04", {"assisted": 1}, {"incident": FIRE}, [None]),
    ("KB-05", {"assisted": 3, "wheelchair": 2}, {"incident": FIRE},
     [None, "vip", "nguy_hiem/khuyet_tat", "nguy_hiem/khuyet_tat,vip"]),
])
def test_every_scenario_has_its_data(client, version, name, groups, extra, orders):  # noqa: F811
    head = crowd(client, **groups)
    made = scenario(client, version, head, **extra)
    assert made.status_code == 200, made.text
    key, hashes = made.json()["id"], set()
    for order in orders:
        found = pack(client, key, order)
        hashes.add(json.dumps(found, sort_keys=True))
        assert {a["name"] for a in found["areas"]} == {a["name"] for a in AREAS}
        assert len({p["rank"] for p in found["audience"]}) > 1 or not order
        for kind, field in (("incident", "incident"), ("blocked", "blocked")):
            assert not extra.get(kind) or found[field] == extra[kind]
        sizes = Counter(p["group"] for p in found["audience"] + found["waiting"])
        assert all(sizes[g] >= n for g, n in groups.items())
    assert len(hashes) == len(orders)
    page = client.get(f"scenarios/{key}").json()
    plan, stand = page["layout"]["suggested"], stand_from(tunnel_spec())
    opened = [d for d in stand.exits if d not in extra.get("blocked", [])]
    assert not crossing(stand, plan) and all(d in exit_choices(stand, opened)[z] for z, d in plan.items())
    if "1" in opened:
        assert {d for z, d in plan.items() if z.startswith("1-")} == {"1"}


def test_order_reaches_the_engine(client, version):  # noqa: F811
    """KB-05: dot sau duoc bao cham hon dung head_start giay, ca hai nguoi di cung nhau."""
    key = scenario(client, version, crowd(client, assisted=2)).json()["id"]
    run = f"scenarios/{key}/runs"
    order = {"order": [["vip"]], "head_start": 60}
    both = [client.post(run, json={"mode": "nearest", "repeats": 1, "priority": p}) for p in (None, order)]
    assert [r.status_code for r in both] == [202, 202], both[1].text
    plain, later = (wait(client, r.json()["id"]) for r in both)
    assert later["request"]["priority"] == order and set(later["stats"]["ranks"]) == {"0", "1"}
    assert plain["input_hash"] != later["input_hash"]
    gap = later["stats"]["ranks"]["1"]["total_time"]["mean"] - plain["stats"]["classes"]["standard"]["total_time"]["mean"]
    assert gap > 30  # khach thuong duoc bao cham 60 giay nen ra muon hon ro
    first = [o["results"]["nearest"]["id"] for o in client.get("scenarios").json() if o["id"] == key]
    assert first == [plain["id"]]  # bang ket qua khong lay phuong an co uu tien
    assert client.post(run, json={"mode": "nearest", "priority": {"order": [["nguy_hiem"]], "head_start": 30}}).status_code == 422
    assert client.post(run, json={"mode": "led"}).status_code == 422


def test_bad_situation_is_refused(client, version):  # noqa: F811
    assert scenario(client, version, crowd(client, assisted=1), incident=FIRE | {"aisle": 8}).status_code == 422
    assert scenario(client, version, crowd(client, assisted=1), blocked=["2"], narrowed=[{"door": "2", "width": 0.9}]).status_code == 422


def test_results_by_ticket_class(client, version):  # noqa: F811
    key = scenario(client, version, crowd(client, assisted=2), narrowed=[{"door": "2", "width": 0.9}]).json()["id"]
    option = client.post(f"scenarios/{key}/runs", json={"mode": "plan", "repeats": 1})
    assert option.status_code == 202, option.text
    done = wait(client, option.json()["id"])
    stats, summary = done["stats"], done["runs"][0]["summary"]
    assert set(stats["classes"]) == {"vip", "standard"} and set(stats["areas"]) == {"VIP", "Thường A", "Thường B"}
    assert stats["areas"]["VIP"]["limit"] == 360 and stats["areas"]["VIP"]["within"] is True
    assert "limit" not in stats["areas"]["Thường A"]
    for kind in ("groups", "areas", "classes", "ranks"):
        assert sum(v["people"] for v in summary[kind].values()) == done["people"]
        assert max(v["total_time"] for v in summary[kind].values()) == pytest.approx(max(v["total_time"] for v in summary["groups"].values()))


def test_live_counts_are_kept(client, version):  # noqa: F811
    key = scenario(client, version, crowd(client, assisted=1)).json()["id"]
    assert client.get(f"scenarios/{key}/live").json() is None
    for at, n in ((10, 3), (20, 7)):
        assert client.post(f"scenarios/{key}/live", json={"at": at, "out": {"1": n, "2": 0}}).status_code == 200
    now = client.get(f"scenarios/{key}/live").json()
    assert now["at"] == 20 and now["out"] == {"1": 7, "2": 0}
    with db.session() as s:
        assert s.query(db.LiveCount).filter_by(scenario_id=key).count() == 4


def test_fire_area_before_and_after(client, version):  # noqa: F811
    """Vung chay chon tren mat bang: chay duoc, tra hanh vi tung nhom, va so duoc voi luc chua chay."""
    left, _, right, _ = stand_from(tunnel_spec()).aisles[1].bounds
    fire = {"kind": "fire", "left": left - 0.5, "right": right + 0.5, "row_from": 2, "row_to": 3, "at": 15, "see": 8}
    head = crowd(client, assisted=2, child=4)
    made = scenario(client, version, head, incident=fire)
    assert made.status_code == 200, made.text
    key = made.json()["id"]
    assert pack(client, key, "nguy_hiem/khuyet_tat")["incident"] == fire
    assert client.get(f"scenarios/{key}/before-fire").json() is None
    assert client.post(f"scenarios/{key}/runs", json={"mode": "led"}).status_code == 422
    plain = scenario(client, version, head).json()["id"]
    before, after = (wait(client, client.post(f"scenarios/{k}/runs", json={"mode": "nearest", "repeats": 1}).json()["id"]) for k in (plain, key))
    assert client.get(f"scenarios/{key}/before-fire").json()["id"] == before["id"]
    seen = after["runs"][0]["summary"]["incident"]
    assert seen["kind"] == "fire" and seen["aisles"] == [2] and seen["rerouted"] > 0 and seen["last_out"] > 15
    groups = after["stats"]["groups"]
    assert {"adult", "assisted", "child"} <= set(groups) and groups["child"]["paired"] == groups["child"]["people"]
    assert sum(g["switched"] for g in groups.values()) == seen["rerouted"] and before["stats"]["groups"]["adult"]["switched"] == 0
    first = client.get(f"runs/{after['runs'][0]['id']}/frames").json()["frames"][0]
    assert all(len(p) == 4 for p in first) and Counter(p[3] for p in first)[GROUPS.index("child")] == groups["child"]["people"]
    for wrong in ({"row_to": 99}, {"right": left - 1}, {"right": 999}, {"kind": "smoke"}, {"at": 0}, {"see": 0}):
        assert scenario(client, version, head, incident=fire | wrong).status_code == 422


def test_wheelchairs_come_from_the_tickets(client):  # noqa: F811
    """Ve ghi bao nhieu xe lan thi engine nhan bay nhieu, qua so cho cua khoang thi phan du cho nhan vien."""
    made, before = add_version(Drawing(**bay_spec()).model_dump(mode="json"))
    try:
        header = "ticket_id,block,row,seat_number,age_group,support,companion_ticket_id"
        for riders, runs in ((0, 0), (2, 2), (6, 4)):
            lines = [header, "A,1,1,1,adult,,"]
            for i in range(riders):
                lines += [f"X{i},1,{i + 2},1,adult,wheelchair,K{i}", f"K{i},1,{i + 2},2,adult,,"]
            files = {"tickets": ("ve.csv", "\n".join(lines), "text/csv")}
            head = client.post("headcounts", data={"name": f"{riders} xe", "source": "files"}, files=files).json()
            assert head["total"] == 1 + 2 * riders and head["simulated"] == 1 + 2 * runs, head
            key = scenario(client, made, head).json()["id"]
            found = pack(client, key)
            assert found["chairs"] == runs and found["people"] == 1 and len(found["waiting"]) == 2 * (riders - runs)
            done = wait(client, client.post(f"scenarios/{key}/runs", json={"mode": "nearest", "repeats": 1}).json()["id"])
            run = done["runs"][0]
            assert run["status"] == "done", run["error"]
            assert run["summary"]["evacuated"] == 1 + runs and run["remaining"] == 0
            sheet = client.get(f"options/{done['id']}/support").json()
            assert sheet["staff"] == sheet["outside"] == riders - runs
            assert sum(row["exit"] == "1" for row in sheet["rows"]) == runs
            if riders == 0:
                # Cùng danh sách vé, phương án lưu trước khi có trường chairs luôn chạy đầy khoang.
                old = {k: v for k, v in found.items() if k != "chairs"}
                text = json.dumps(old, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
                digest = hashlib.sha256(text.replace('"seat_class":"standard"', '"seat_class":"thuong"').encode()).hexdigest()  # hồi đó hạng ghế còn tên cũ
                assert digest != done["input_hash"] and EngineInput(**old).fingerprint() == digest
                with db.session() as s:
                    w = Workflow(s, SimpleNamespace(organization_id="initial", role="engineer"))
                    option = SimpleNamespace(scenario_id=key, input_hash=digest, request=done["request"])
                    assert w.job(option)["chairs"] is None
        head = crowd(client, wheelchair=3)
        mixed = pack(client, scenario(client, made, head).json()["id"])
        assert mixed["chairs"] == 3 and head["simulated"] == head["total"] == mixed["people"] + 6
        assert pack(client, scenario(client, made, crowd(client, wheelchair=0)).json()["id"])["chairs"] == 0
        assert "chairs" not in pack(client, scenario(client, made, crowd(client, child=1)).json()["id"])
        full = client.post("headcounts", data={"name": "Kín ghế", "source": "full"}).json()
        assert "chairs" not in pack(client, scenario(client, made, full).json()["id"])
        fixed = client.post("headcounts", data={"name": "Đặt nhóm", "source": "mix",
                                               "groups": json.dumps({"adult": 3, "wheelchair": 2})}).json()
        assert fixed["simulated"] == fixed["total"] == 5
        assert pack(client, scenario(client, made, fixed).json()["id"])["people"] == 1
        pair = "\n".join([header, "X,1,2,1,adult,wheelchair,K", "K,1,2,2,adult,,"])
        head = client.post("headcounts", data={"name": "Một cặp", "source": "files"}, files={"tickets": ("ve.csv", pair, "text/csv")}).json()
        key = scenario(client, made, head).json()["id"]
        found = pack(client, key)
        assert found["people"] == 0 and found["audience"] == [] and found["chairs"] == 1
        done = wait(client, client.post(f"scenarios/{key}/runs", json={"mode": "nearest", "repeats": 1}).json()["id"])
        assert done["runs"][0]["summary"]["evacuated"] == 1, done["runs"]
        over = client.post("headcounts", data={"name": "qua", "source": "mix", "groups": json.dumps({"adult": 5, "wheelchair": 5})})
        assert over.status_code == 422, over.text
    finally:
        with db.session() as s:
            s.get(db.Organization, "initial").stand_id = before
            s.commit()


def test_wheelchair_bay_runs_from_the_web(client, version):  # noqa: F811
    """Khoang xe lan chay chung voi khan gia; loi khong bac bi dong thi xe cho nhan vien tai khoang."""
    made, before = add_version(Drawing(**bay_spec()).model_dump(mode="json"))
    try:
        head = crowd(client, assisted=1, child=2)
        for blocked, waits in (([], 0), (["1"], 4)):
            key = scenario(client, made, head, blocked=blocked).json()["id"]
            page = client.get(f"scenarios/{key}").json()
            assert page["layout"]["bays"][0]["places"] == 4 and len(page["layout"]["seats"]) == head["total"]
            done = wait(client, client.post(f"scenarios/{key}/runs", json={"mode": "nearest", "repeats": 1}).json()["id"])
            assert done["stats"]["chairs"] == {"places": 4, "waiting": waits} and done["stats"]["stuck"] == 0
            assert (done["stats"]["groups"].get("wheelchair") or {}).get("people", 0) == 4 - waits
            assert sum(a["people"] for a in done["stats"]["areas"].values()) == head["total"]
    finally:
        with db.session() as s:
            s.get(db.Organization, "initial").stand_id = before
            s.commit()

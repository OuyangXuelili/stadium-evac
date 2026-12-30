"""Dau vao chuan cua mot tran: tu bang du lieu khach toi ket qua mo phong, qua ba khu. Khan dai va khach deu la gia lap."""
import json
import re
import sqlite3
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import create_engine, select

import db
from scripts import match as command, send_tables
from scripts.load_stand import load

from .test_api import client, engineer, login, wait  # noqa: F401
from .test_stairwell import well_spec

# Bang du lieu khach cua nhom (du_lieu/bang.sql, nhanh vu, ban f92d091), ten bang va ten cot doi sang tieng Anh, cot tu tang doi cho hop SQLite
TABLES = """
CREATE TABLE areas (area_id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE,
  seat_class TEXT NOT NULL CHECK (seat_class IN ('vip', 'standard', 'wheelchair')), UNIQUE (area_id, seat_class));
CREATE TABLE seats (seat_id INTEGER PRIMARY KEY, area_id INTEGER NOT NULL, seat_class TEXT NOT NULL,
  block INTEGER NOT NULL, row INTEGER NOT NULL, seat_number INTEGER NOT NULL, UNIQUE (block, row, seat_number), UNIQUE (seat_id, seat_class),
  FOREIGN KEY (area_id, seat_class) REFERENCES areas(area_id, seat_class));
CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, support TEXT NOT NULL DEFAULT '' CHECK (support IN ('', 'assisted', 'wheelchair')));
CREATE TABLE tickets (ticket_id TEXT PRIMARY KEY, seat_id INTEGER NOT NULL UNIQUE, customer_id INTEGER NOT NULL UNIQUE REFERENCES customers(customer_id),
  seat_class TEXT NOT NULL, age_group TEXT NOT NULL CHECK (age_group IN ('child', 'young', 'adult', 'older')),
  companion_ticket_id TEXT REFERENCES tickets(ticket_id), FOREIGN KEY (seat_id, seat_class) REFERENCES seats(seat_id, seat_class));
CREATE TABLE events (event_id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_id TEXT NOT NULL REFERENCES tickets(ticket_id),
  event_type TEXT NOT NULL CHECK (event_type IN ('ticket_scan', 'face_scan', 'seat_enter', 'seat_leave')), occurred_at TIMESTAMPTZ NOT NULL, location TEXT);
"""
GOOD = {"ticket_id": "V1", "block": 1, "row": 1, "seat_number": 1, "age_group": "adult"}


@pytest.fixture(scope="module")
def stands(client, tmp_path_factory):  # noqa: F811
    folder, venue, found = tmp_path_factory.mktemp("tran"), uuid.uuid4().hex, {}
    (folder / "a.json").write_text(json.dumps(well_spec()), encoding="utf-8")
    blocks = 9  # du cho moi khoi
    for code, x, turn, areas in (("A", 0, 0, None), ("VIP", 40, 180, [{"name": "VIP", "class": "vip", "blocks": list(range(1, blocks + 1))}]), ("B", 40, 0, None)):
        config = folder / "khu.json"
        config.write_text(json.dumps({"venue": venue, "name": f"Khu {code}", "drawing": "a.json", "default": False, **({"areas": areas} if areas else {}),
                                      "facts": {"limit": 360, "place": {"code": code, "x": x, "y": 0, "turn": turn}}}), encoding="utf-8")
        found[code] = load(config)["stand"]
    return found


@pytest.fixture
def match(client, stands):  # noqa: F811
    r = client.post("intakes", json={"name": "Trận", "match_date": "2026-12-24"}, headers={"x-stand": stands["A"]})
    assert r.status_code == 200, r.text
    return r.json()


def call(client, match, method, path, body=None, key=None):  # noqa: F811
    return client.request(method, f"intakes/{match['id']}/{path}", json=body, headers={"X-API-Key": match["write_key"] if key is None else key})


def send(client, match, path, rows, method="POST"):  # noqa: F811
    r = call(client, match, method, path, {"rows": rows})
    assert r.status_code == 200, r.text
    return {k: v for k, v in r.json().items() if v and k not in ("received", "saved")}


def state(client, match):  # noqa: F811
    return call(client, match, "GET", "status").json()


def settle(client, match):  # noqa: F811
    return client.post(f"intakes/{match['id']}/headcounts", json={"name": "Chốt"})


def event(code, kind, at, **more):
    return {"ticket_id": code, "event_type": kind, "occurred_at": f"2026-12-{at}+07:00", **more}


class Sender:
    """Goi API bang khoa ghi, nhu httpx.Client trong scripts/send_tables.py."""

    def __init__(self, client, match):  # noqa: F811
        self.get = lambda path: call(client, match, "GET", path)
        self.put = lambda path, json: call(client, match, "PUT", path, json)
        self.post = lambda path, json: call(client, match, "POST", path, json)


def test_from_guest_tables_to_result(client, stands, match, tmp_path):  # noqa: F811
    plan = call(client, match, "GET", "seat-map").json()
    assert [(k["name"], k["seat_class"]) for k in plan["areas"]] == [("A", "standard"), ("VIP", "vip"), ("B", "standard")]
    assert len({(g["block"], g["row"], g["seat_number"]) for g in plan["seats"]}) == len(plan["seats"]) == sum(k["seat_count"] for k in plan["areas"])

    t, guests, sender = sqlite3.connect(tmp_path / "khach.db"), create_engine(f"sqlite:///{(tmp_path / 'khach.db').as_posix()}"), Sender(client, match)
    t.execute("PRAGMA foreign_keys=ON")
    t.executescript(TABLES)
    send_tables.load_seats(sender, guests)
    with pytest.raises(SystemExit, match="đã có dữ liệu"):
        send_tables.load_seats(sender, guests)
    area = {k["name"]: n for n, k in enumerate(plan["areas"], 1)}
    picked = [n for k in area for n in [i for i, g in enumerate(plan["seats"], 1) if g["area"] == k][:6]]
    for n in picked:
        t.execute("INSERT INTO customers VALUES (?,?)", (n, "assisted" if n == picked[0] else ""))
        t.execute("INSERT INTO tickets VALUES (?,?,?,?,?,NULL)", (f"V{n}", n, n, plan["seats"][n - 1]["seat_class"], "adult"))
        t.execute("INSERT INTO events (ticket_id,event_type,occurred_at,location) VALUES (?,'ticket_scan','2026-12-24 18:30:05+07','C1')", (f"V{n}",))
        t.execute("INSERT INTO events (ticket_id,event_type,occurred_at) VALUES (?,'seat_enter','2026-12-24T11:45:20Z')", (f"V{n}",))
    t.execute("UPDATE tickets SET companion_ticket_id=? WHERE ticket_id=?", (f"V{picked[1]}", f"V{picked[0]}"))
    t.commit()

    tried = send_tables.trial(sender, guests)
    assert tried["valid"] and [a["in_seat"] for a in tried["status_after"]["by_area"]] == [6, 6, 6] and state(client, match)["tickets"] == 0
    got, last = send_tables.send(sender, guests)
    assert [(g["new"], g["errors"], g["ignored_columns"]) for _, g in got] == [(18, [], []), (36, [], [])] and last == 36
    assert [(g["new"], g["duplicate"]) for _, g in send_tables.send(sender, guests, last)[0]] == [(0, 18), (0, 36)]
    assert send(client, match, "camera", [{"exit_id": f"{k}-1", "start_time": "2026-12-24T18:00:00+07:00", "end_time": "2026-12-24T19:00:00+07:00", "count_in": 6, "count_out": 0} for k in area]) == {"new": 3}
    now = state(client, match)
    assert now["must_fix"] == [] and [(a["area"], a["tickets"], a["entered"], a["in_seat"], a["camera"]) for a in now["by_area"]] == [(k, 6, 6, 6, 6) for k in area]

    heads = settle(client, match).json()["headcounts"]
    assert [(h["area"], h["total"], h["chosen"]) for h in heads] == [(k, 6, "camera") for k in area]
    with db.session() as s:
        crowd = s.scalars(select(db.Audience).where(db.Audience.headcount_id == heads[0]["id"])).all()
        labels = {i.idx: (i.block, i.row, i.number) for i in s.scalars(select(db.Seat).where(db.Seat.version_id == heads[0]["version_id"]))}
        assert {labels[p.seat] for p in crowd} == {(g["block"], g["row"], g["seat_number"]) for g in plan["seats"][:6]}
        assert sorted(p.person_group for p in crowd if p.mate is not None) == ["adult", "assisted"]

    scenario = client.post(f"stand-versions/{heads[0]['version_id']}/scenarios", json={"name": "Thử", "headcount_id": heads[0]["id"]})
    assert scenario.status_code == 200, scenario.text
    option = client.post(f"scenarios/{scenario.json()['id']}/runs", json={"mode": "nearest", "repeats": 1})
    assert option.status_code == 202, option.text
    wait(client, option.json()["id"])
    client.cookies.clear()  # noi gui khong dang nhap, chi co khoa doc
    got = call(client, match, "GET", "results", key=match["read_key"]).json()
    assert [g["area"] for g in got] == list(area)
    one = got[0]["scenarios"][0]["options"][0]
    assert one["people"] == 6 and one["runs"][0]["remaining"] == 0 and one["runs"][0]["total_time"] > 0 and one["total_time"]["mean"] == one["runs"][0]["total_time"]
    path = f"runs/{one['runs'][0]['id']}/frames"
    assert call(client, match, "GET", path, key=match["read_key"]).json()["frames"]
    assert call(client, match, "GET", "runs/khong-co/frames", key=match["read_key"]).status_code == 404


def test_keys(client, match, stands):  # noqa: F811
    other = client.post("intakes", json={"name": "Khác", "match_date": "2026-12-24"}, headers={"x-stand": stands["A"]}).json()
    for key in ("", "sai", other["write_key"], other["read_key"]):
        assert call(client, match, "GET", "status", key=key).status_code == 401
        assert call(client, match, "POST", "tickets", {"rows": [GOOD]}, key).status_code == 401
    assert call(client, {"id": "khong-co"}, "GET", "status", key="sai").status_code == 401
    for method, path, body in (("PUT", "tickets", {"rows": [GOOD]}), ("POST", "tickets", {"rows": [GOOD]}), ("POST", "events", {"rows": [event("V1", "seat_enter", "24T19:00")]}),
                               ("POST", "camera", {"rows": [{}]}), ("POST", "validate", {"tickets": [GOOD]})):
        assert call(client, match, method, path, body, match["read_key"]).status_code == 403, path
    for path in ("status", "seat-map", "results"):
        assert call(client, match, "GET", path, key=match["read_key"]).status_code == 200
    fresh = client.post(f"intakes/{match['id']}/keys/write").json()["write_key"]
    assert call(client, match, "POST", "tickets", {"rows": [GOOD]}).status_code == 401
    assert call(client, match, "POST", "tickets", {"rows": [GOOD]}, fresh).status_code == 200
    login(client, "viewer")
    assert client.post("intakes", json={"name": "A", "match_date": "2026-12-24"}).status_code == 403
    assert client.post(f"intakes/{match['id']}/keys/write").status_code == 403 and settle(client, match).status_code == 403
    assert not any(k in client.get("intakes").text for k in ("salt", "_key", fresh))
    login(client, "engineer")
    assert client.post(f"intakes/{match['id']}/close").json()["closed_at"]
    assert call(client, match, "POST", "tickets", {"rows": [GOOD]}, fresh).status_code == 409
    assert call(client, match, "GET", "status", key=fresh).status_code == 200


def test_after_midnight(client, match):  # noqa: F811
    send(client, match, "tickets", [GOOD, GOOD | {"ticket_id": "V2", "seat_number": 2}], "PUT")
    log = [event("V1", "ticket_scan", "24T23:10:00", location="C1"), event("V1", "seat_enter", "24T23:20:00"), event("V1", "seat_leave", "25T00:05:10"),
           event("V2", "ticket_scan", "24T23:11:00"), event("V2", "seat_enter", "24T23:30:10"), event("V2", "seat_leave", "24T23:30:40"), event("V2", "seat_enter", "25T00:10:00")]
    send(client, match, "events", log[::-1])  # toi nguoc thu tu
    one = state(client, match)["by_area"][0]
    assert (one["in_seat"], one["left_seat"]) == (1, 1) and state(client, match)["latest_event"] == "00:10:00 ngày 25/12"
    head = settle(client, match).json()["headcounts"][0]
    assert head["total"] == 2 and head["events"] == [23 * 60 + 20, 24 * 60 + 10] and not any("bỏ qua" in n for n in head["notes"])

    def seated(at):
        return sum(r["people"] for r in client.get(f"headcounts/{head['id']}/at/{at}").json()["rows"] if r["status"] == "in_seat")
    assert [seated(at) for at in ("23:19", "23:20", "23:30", "24:04", "24:05", "24:10")] == [0, 1, 1, 1, 0, 1]
    shot = client.post(f"headcounts/{head['id']}/snapshot", json={"at": "24:10", "name": "Sự cố"})
    assert shot.status_code == 200 and shot.json()["total"] == 1
    assert len(call(client, match, "GET", "results").json()) == 2  # lan chot tai mot thoi diem cung thuoc dot nay


def test_seat_change_cancel_and_resend(client, match):  # noqa: F811
    whole = [GOOD, GOOD | {"ticket_id": "V2", "seat_number": 2}, GOOD | {"ticket_id": "V3", "seat_number": 3}]
    assert send(client, match, "tickets", whole, "PUT") == {"new": 3} and send(client, match, "tickets", whole, "PUT") == {"duplicate": 3}
    # V1 va V2 doi ghe cho nhau, V3 bi huy: gui lai ca danh sach
    assert send(client, match, "tickets", [GOOD | {"seat_number": 2}, GOOD | {"ticket_id": "V2"}], "PUT") == {"updated": 2, "cancelled": 1}
    assert (state(client, match)["tickets"], state(client, match)["cancelled_tickets"]) == (2, 1)
    assert send(client, match, "tickets", whole, "PUT") == {"updated": 3} and state(client, match)["tickets"] == 3  # V3 ban lai
    # sua tung ve
    assert send(client, match, "tickets", [GOOD | {"seat_number": 4, "updated_at": "2026-12-20T10:00:00+07:00"}]) == {"outdated": 1}
    assert send(client, match, "tickets", [{"ticket_id": "V3", "status": "cancelled"}]) == {"updated": 1}
    early = GOOD | {"ticket_id": "V9", "seat_number": 4, "updated_at": "2026-01-02T10:00:00+07:00"}
    late = early | {"seat_number": 5, "updated_at": "2026-01-03T10:00:00+07:00"}
    assert send(client, match, "tickets", [late, early]) == {"new": 1, "outdated": 1} and send(client, match, "tickets", [early]) == {"outdated": 1}
    # danh sach thieu V9 roi gui lai co V9, gio cap nhat van nhu cu: ve phai song lai
    send(client, match, "tickets", whole, "PUT")
    assert send(client, match, "tickets", [*whole, late], "PUT") == {"duplicate": 3, "updated": 1} and state(client, match)["tickets"] == 4
    # ban ve cua ghe dang co nguoi: nhan, nhung bao phai sua va khong cho chot
    send(client, match, "tickets", [GOOD | {"ticket_id": "V5"}])
    send(client, match, "events", [event("V1", "ticket_scan", "24T18:00")])
    assert state(client, match)["must_fix"] == ["Khối 1, hàng 1, ghế 1 đang có hai vé"]
    assert settle(client, match).status_code == 422 and "hai vé" in settle(client, match).json()["detail"]
    send(client, match, "tickets", [{"ticket_id": "V5", "status": "cancelled"}])
    assert settle(client, match).status_code == 200


def test_camera_can_be_corrected(client, match):  # noqa: F811
    row = {"exit_id": "A-1", "start_time": "2026-12-24T19:00:00+07:00", "end_time": "2026-12-24T19:15:00+07:00", "count_in": 50, "count_out": 1}
    assert send(client, match, "camera", [row, row | {"exit_id": "B-1"}]) == {"new": 2}
    assert send(client, match, "camera", [row | {"count_in": 40, "start_time": "2026-12-24T12:00:00Z"}]) == {"updated": 1}  # cung mot luc, viet theo gio quoc te
    assert [a["camera"] for a in state(client, match)["by_area"]] == [39, None, 49]
    send(client, match, "camera", [row | {"start_time": "2026-12-24T19:10:00+07:00"}])
    assert "chồng lên" in state(client, match)["must_fix"][0]
    send(client, match, "camera", [row | {"start_time": "2026-12-24T19:10:00+07:00", "count_in": 0, "count_out": 0}])
    assert state(client, match)["must_fix"] == []


def test_the_whole_day_by_command(client, stands):  # noqa: F811
    """Mo dot, xem, chot, chay, dong bang lenh, dung nhu huong dan cho may cua ky su."""
    said, client.headers["x-stand"] = [], stands["A"]
    try:
        with pytest.raises(SystemExit, match="Email hoặc mật khẩu"):
            command.enter(client, "engineer@example.org", "sai-mat-khau")
        command.enter(client, "engineer@example.org", "test-only-engineer")
        match = command.open_match(client, "Trận", "2026-12-24", said.append)  # noqa: F811
        with pytest.raises(SystemExit, match="chưa chốt"):
            command.play(client, match["id"], 1, said.append)
        with pytest.raises(SystemExit, match="Chưa nhận được vé"):
            command.settle(client, match["id"], "Chốt", said.append)
        send(client, match, "tickets", [GOOD, GOOD | {"ticket_id": "V2", "seat_number": 2}])
        send(client, match, "events", [event("V1", "ticket_scan", "24T18:00"), event("V2", "ticket_scan", "24T18:01")])
        command.show(client, match["id"], match["read_key"], said.append)
        assert "  khu A: 2 vé, 2 đã vào, 0 ở ghế, 0 rời ghế" in said
        command.settle(client, match["id"], "Chốt", said.append)
        assert "Khu A: 2 người, lấy theo vé" in said and "Chưa có ai vào: khu VIP, B" in said
        option, = command.play(client, match["id"], 1, said.append)
        assert wait(client, option)["runs"][0]["status"] == "done"
        # camera dem gap doi so ve: khong tu chon, noi ro cho nguoi truc
        send(client, match, "camera", [{"exit_id": "A-1", "start_time": "2026-12-24T18:00:00+07:00", "end_time": "2026-12-24T19:00:00+07:00", "count_in": 4, "count_out": 0}])
        assert not command.settle(client, match["id"], "Lần 2", said.append)[0]["chosen"] and "CHƯA CHỐT" in " ".join(said)
        assert command.play(client, match["id"], 1, said.append) == []
        assert match["write_key"] in said[0]
    finally:
        del client.headers["x-stand"]


def test_camera_set_to_zero_does_not_block_the_count(client, match):  # noqa: F811
    """Gui nham camera thi chi sua ve 0 duoc, khong xoa duoc. Sua xong phai chot duoc theo ve."""
    send(client, match, "tickets", [GOOD])
    send(client, match, "events", [event("V1", "ticket_scan", "24T18:00")])
    row = {"exit_id": "A-1", "start_time": "2026-12-24T19:00:00+07:00", "end_time": "2026-12-24T19:15:00+07:00", "count_in": 50, "count_out": 0}
    send(client, match, "camera", [row])
    send(client, match, "camera", [row | {"count_in": 0}])
    head = settle(client, match).json()["headcounts"][0]
    assert (head["total"], head["chosen"], head["camera"]) == (1, "tickets", None)


def test_wrong_shape_is_never_called_good(client, match):  # noqa: F811
    """Gui thu nham dang ma tra ve dat thi nguoi gui tuong du lieu da dung."""
    def said(path, body, method="POST"):
        r = call(client, match, method, path, body)
        assert r.status_code == 422, r.text
        return r.json()["detail"]
    assert "chỉ có: tickets, events, camera" in said("validate", {"rows": [GOOD]}) and "ít nhất một dòng" in said("validate", {})
    assert "event," in said("validate", {"tickets": [GOOD], "event": []})
    assert '{"rows": [...]}' in said("tickets", [GOOD], "PUT") and "ít nhất một dòng" in said("events", {"rows": []})
    assert "tối đa 10000 dòng" in said("events", {"rows": [{}] * 10_001}) and "tên cột" in said("tickets", {"rows": ["V1"]})
    assert call(client, match, "POST", "validate", {"tickets": [GOOD], "events": None}).json()["valid"]


def test_whole_numbers_written_with_a_point(client, match):  # noqa: F811
    assert send(client, match, "tickets", [GOOD | {"block": 1.0, "seat_number": "1"}]) == {"new": 1} and send(client, match, "tickets", [GOOD]) == {"duplicate": 1}
    assert call(client, match, "POST", "tickets", {"rows": [GOOD | {"block": 1.5}]}).status_code == 422


@pytest.mark.parametrize("path, row, column, reason", [
    ("tickets", {"seat_number": 999}, "seat_number", "không có ghế khối 1, hàng 1, ghế 999"), ("tickets", {"seat_number": "x"}, "seat_number", "số nguyên"),
    ("tickets", {"block": None}, "block", "để trống"), ("tickets", {"area": "VIP"}, "area", "thuộc khu A"), ("tickets", {"seat_class": "vip"}, "seat_class", "hạng standard"),
    ("tickets", {"age_group": "em_be"}, "age_group", "adult"), ("tickets", {"ticket_id": " "}, "ticket_id", "1 đến 64"), ("tickets", {"support": ["x"]}, "support", "chữ hoặc số"),
    ("tickets", {"updated_at": "2099-01-01T00:00:00Z"}, "updated_at", "tương lai"),
    ("events", {"occurred_at": "19:05"}, "occurred_at", "không phải ngày giờ"), ("events", {"occurred_at": "2026-12-24T19:05:00"}, "occurred_at", "thiếu múi giờ"),
    ("events", {"occurred_at": "2026-12-20T19:05:00+07:00"}, "occurred_at", "ngoài thời gian"), ("events", {"event_type": "qua_cong"}, "event_type", "ticket_scan"),
    ("camera", {"exit_id": "1"}, "exit_id", "A-1"), ("camera", {"end_time": "2026-12-24T18:00:00+07:00"}, "end_time", "phải sau"), ("camera", {"count_in": -1}, "count_in", "số nguyên")])
def test_wrong_rows_come_back_with_the_reason(client, match, path, row, column, reason):  # noqa: F811
    good = {"tickets": GOOD, "events": event("V1", "ticket_scan", "24T19:00"),
            "camera": {"exit_id": "A-1", "start_time": "2026-12-24T19:00:00+07:00", "end_time": "2026-12-24T19:15:00+07:00", "count_in": 1, "count_out": 0}}[path]
    r = call(client, match, "POST", path, {"rows": [good | row, good]})
    assert r.status_code == 200 and r.json()["new"] == 1, r.text  # dong dung van duoc nhan
    assert [(e["line"], e["column"]) for e in r.json()["errors"]] == [(1, column)] and reason in r.json()["errors"][0]["reason"]
    assert call(client, match, "POST", path, {"rows": [good | row]}).status_code == 422
    if path == "tickets":
        whole = call(client, match, "PUT", path, {"rows": [GOOD | {"ticket_id": "V7", "seat_number": 2}, good | row]})
        assert whole.status_code == 422 and whole.json()["errors"][0]["line"] == 2 and state(client, match)["tickets"] == 1


def test_whole_list_reports_every_problem_at_once(client, match):  # noqa: F811
    rows = [GOOD, GOOD | {"ticket_id": "V2"}, GOOD | {"seat_number": 3}, GOOD | {"ticket_id": "V4", "row": 99, "age_group": "x"}]
    got = call(client, match, "PUT", "tickets", {"rows": rows}).json()
    assert [(e["line"], e["column"]) for e in got["errors"]] == [(3, "ticket_id"), (4, "age_group"), (2, "seat_number")] and not got["saved"]
    lost = call(client, match, "PUT", "tickets", {"rows": [GOOD | {"companion_ticket_id": "V8"}]})
    assert lost.status_code == 422 and lost.json()["errors"][0]["column"] == "companion_ticket_id"
    assert call(client, match, "PUT", "tickets", {"rows": []}).status_code == 422 and state(client, match)["tickets"] == 0


def test_unknown_columns_are_named_not_refused(client, match):  # noqa: F811
    assert send(client, match, "tickets", [GOOD | {"ghi_chu": "abc", "ho_ten": "Khách Bí Mật"}]) == {"new": 1, "ignored_columns": ["ghi_chu", "ho_ten"]}
    send(client, match, "events", [event("V1", "ticket_scan", "24T18:00")])
    with db.session() as s:
        kept = s.scalars(select(db.IntakeRow).where(db.IntakeRow.intake_id == match["id"])).all()
        text = " ".join(r.key + json.dumps(r.body, ensure_ascii=False) for r in kept)
        assert len(kept) == 2 and "Bí Mật" not in text and not re.search(r"\bV1\b", text)
        item = s.get(db.Intake, match["id"])
        assert not {match["write_key"], match["read_key"]} & {item.write_key, item.read_key}


def test_families_and_tickets_without_seats(client, match):  # noqa: F811
    child = {"age_group": "child", "companion_ticket_id": "V1"}
    send(client, match, "tickets", [GOOD, GOOD | child | {"ticket_id": "V2", "seat_number": 2}, GOOD | child | {"ticket_id": "V3", "seat_number": 3},
                               GOOD | {"ticket_id": "V4", "seat_number": 4, "companion_ticket_id": "V5"}, GOOD | {"ticket_id": "V5", "seat_number": 5}], "PUT")
    assert settle(client, match).status_code == 422  # chua co su kien nao
    send(client, match, "events", [event(c, "ticket_scan", "24T18:00") for c in ("V1", "V2", "V3", "V4", "LA")])
    send(client, match, "tickets", [{"ticket_id": "V5", "status": "cancelled"}])
    assert state(client, match)["entered_without_ticket"] == 1
    got = settle(client, match).json()
    notes = " ".join(got["headcounts"][0]["notes"])
    assert got["empty_areas"] == ["VIP", "B"] and got["headcounts"][0]["total"] == 4
    assert all(t in notes for t in ("1 vé đi kèm một người đã có cặp", "1 vé đi kèm một vé đã hủy", "1 mã trong sự kiện"))


def test_same_rows_sent_at_once(client, match):  # noqa: F811
    rows = [event(f"V{n}", "ticket_scan", "24T18:00") for n in range(300)]
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(lambda _: call(client, match, "POST", "events", {"rows": rows}), range(8)))
    assert [r.status_code for r in got] == [200] * 8, [r.text for r in got if r.status_code != 200][:1]
    assert sum(r.json()["new"] for r in got) == 300 == state(client, match)["events"]


def test_new_drawing_needs_a_new_intake(client, stands, match):  # noqa: F811
    send(client, match, "tickets", [GOOD], "PUT")
    send(client, match, "events", [event("V1", "ticket_scan", "24T18:00")])
    with db.session() as s:
        stand = s.get(db.Stand, stands["A"])
        old = s.get(db.StandVersion, stand.current_id)
        new = db.StandVersion(organization_id=old.organization_id, stand_id=old.stand_id, spec=old.spec, created=old.created + 1, confirmed_at=1.0)
        s.add(new)
        s.flush()
        stand.current_id = new.id
        s.commit()
    r = settle(client, match)
    assert r.status_code == 409 and "Mặt bằng khu A đã đổi" in r.json()["detail"]


def test_old_names_are_refused(client, match):  # noqa: F811
    """Chi nhan ten tieng Anh: gui ten cu thi bao thieu cot, khong am tham bo qua."""
    old = {"ma_ve": "V1", "khoi": 1, "hang": 1, "so_ghe": 1, "loai_ve": "nguoi_lon"}
    r = call(client, match, "POST", "tickets", {"rows": [old]})
    assert r.status_code == 422 and {e["column"] for e in r.json()["errors"]} == {"ticket_id", "block", "row", "seat_number", "age_group"}
    assert r.json()["ignored_columns"] == sorted(old)
    assert call(client, match, "POST", "tickets", {"dong": [GOOD]}).status_code == 422
    assert client.post(f"dot-nhan/{match['id']}/ve", json={"rows": [GOOD]}, headers={"X-API-Key": match["write_key"]}).status_code == 404

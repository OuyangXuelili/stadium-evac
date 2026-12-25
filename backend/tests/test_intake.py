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

# Bang du lieu khach cua nhom (du_lieu/bang.sql, nhanh vu, ban f92d091), chi doi cot tu tang cho hop SQLite
TABLES = """
CREATE TABLE khu (khu_id INTEGER PRIMARY KEY, ten TEXT NOT NULL UNIQUE,
  hang_ve TEXT NOT NULL CHECK (hang_ve IN ('vip', 'thuong', 'xe_lan')), UNIQUE (khu_id, hang_ve));
CREATE TABLE ghe (ghe_id INTEGER PRIMARY KEY, khu_id INTEGER NOT NULL, hang_ve TEXT NOT NULL,
  khoi INTEGER NOT NULL, hang INTEGER NOT NULL, so_ghe INTEGER NOT NULL, UNIQUE (khoi, hang, so_ghe), UNIQUE (ghe_id, hang_ve),
  FOREIGN KEY (khu_id, hang_ve) REFERENCES khu(khu_id, hang_ve));
CREATE TABLE khach (khach_id INTEGER PRIMARY KEY, ho_tro TEXT NOT NULL DEFAULT '' CHECK (ho_tro IN ('', 'di_kem', 'xe_lan')));
CREATE TABLE ve (ma_ve TEXT PRIMARY KEY, ghe_id INTEGER NOT NULL UNIQUE, khach_id INTEGER NOT NULL UNIQUE REFERENCES khach(khach_id),
  hang_ve TEXT NOT NULL, loai_ve TEXT NOT NULL CHECK (loai_ve IN ('tre_em', 'nguoi_tre', 'nguoi_lon', 'nguoi_gia')),
  ma_ve_di_kem TEXT REFERENCES ve(ma_ve), FOREIGN KEY (ghe_id, hang_ve) REFERENCES ghe(ghe_id, hang_ve));
CREATE TABLE su_kien (su_kien_id INTEGER PRIMARY KEY AUTOINCREMENT, ma_ve TEXT NOT NULL REFERENCES ve(ma_ve),
  loai TEXT NOT NULL CHECK (loai IN ('quet_ve', 'quet_mat', 'vao_ghe', 'roi_ghe')), thoi_gian TIMESTAMPTZ NOT NULL, diem TEXT);
"""
GOOD = {"ma_ve": "V1", "khoi": 1, "hang": 1, "so_ghe": 1, "loai_ve": "nguoi_lon"}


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
    r = client.post("dot-nhan", json={"ten": "Trận", "ngay": "2026-12-24"}, headers={"x-stand": stands["A"]})
    assert r.status_code == 200, r.text
    return r.json()


def call(client, match, method, path, body=None, key=None):  # noqa: F811
    return client.request(method, f"dot-nhan/{match['id']}/{path}", json=body, headers={"X-API-Key": match["khoa_ghi"] if key is None else key})


def send(client, match, path, rows, method="POST"):  # noqa: F811
    r = call(client, match, method, path, {"dong": rows})
    assert r.status_code == 200, r.text
    return {k: v for k, v in r.json().items() if v and k not in ("nhan", "da_ghi")}


def state(client, match):  # noqa: F811
    return call(client, match, "GET", "tinh-trang").json()


def settle(client, match):  # noqa: F811
    return client.post(f"dot-nhan/{match['id']}/chot", json={"ten": "Chốt"})


def event(code, kind, at, **more):
    return {"ma_ve": code, "loai": kind, "thoi_gian": f"2026-12-{at}+07:00", **more}


class Sender:
    """Goi API bang khoa ghi, nhu httpx.Client trong scripts/send_tables.py."""

    def __init__(self, client, match):  # noqa: F811
        self.get = lambda path: call(client, match, "GET", path)
        self.put = lambda path, json: call(client, match, "PUT", path, json)
        self.post = lambda path, json: call(client, match, "POST", path, json)


def test_from_guest_tables_to_result(client, stands, match, tmp_path):  # noqa: F811
    plan = call(client, match, "GET", "mat-bang").json()
    assert [(k["ten"], k["hang_ve"]) for k in plan["khu"]] == [("A", "thuong"), ("VIP", "vip"), ("B", "thuong")]
    assert len({(g["khoi"], g["hang"], g["so_ghe"]) for g in plan["ghe"]}) == len(plan["ghe"]) == sum(k["tong_ghe"] for k in plan["khu"])

    t, guests, sender = sqlite3.connect(tmp_path / "khach.db"), create_engine(f"sqlite:///{(tmp_path / 'khach.db').as_posix()}"), Sender(client, match)
    t.execute("PRAGMA foreign_keys=ON")
    t.executescript(TABLES)
    send_tables.load_seats(sender, guests)
    with pytest.raises(SystemExit, match="đã có dữ liệu"):
        send_tables.load_seats(sender, guests)
    area = {k["ten"]: n for n, k in enumerate(plan["khu"], 1)}
    picked = [n for k in area for n in [i for i, g in enumerate(plan["ghe"], 1) if g["khu"] == k][:6]]
    for n in picked:
        t.execute("INSERT INTO khach VALUES (?,?)", (n, "di_kem" if n == picked[0] else ""))
        t.execute("INSERT INTO ve VALUES (?,?,?,?,?,NULL)", (f"V{n}", n, n, plan["ghe"][n - 1]["hang_ve"], "nguoi_lon"))
        t.execute("INSERT INTO su_kien (ma_ve,loai,thoi_gian,diem) VALUES (?,'quet_ve','2026-12-24 18:30:05+07','C1')", (f"V{n}",))
        t.execute("INSERT INTO su_kien (ma_ve,loai,thoi_gian) VALUES (?,'vao_ghe','2026-12-24T11:45:20Z')", (f"V{n}",))
    t.execute("UPDATE ve SET ma_ve_di_kem=? WHERE ma_ve=?", (f"V{picked[1]}", f"V{picked[0]}"))
    t.commit()

    tried = send_tables.trial(sender, guests)
    assert tried["dat"] and [a["o_ghe"] for a in tried["sau_khi_nhan"]["theo_khu"]] == [6, 6, 6] and state(client, match)["ve"] == 0
    got, last = send_tables.send(sender, guests)
    assert [(g["moi"], g["loi"], g["cot_bo_qua"]) for _, g in got] == [(18, [], []), (36, [], [])] and last == 36
    assert [(g["moi"], g["trung"]) for _, g in send_tables.send(sender, guests, last)[0]] == [(0, 18), (0, 36)]
    assert send(client, match, "camera", [{"loi_ra": f"{k}-1", "tu": "2026-12-24T18:00:00+07:00", "den": "2026-12-24T19:00:00+07:00", "vao": 6, "ra": 0} for k in area]) == {"moi": 3}
    now = state(client, match)
    assert now["can_sua"] == [] and [(a["khu"], a["ve"], a["da_vao"], a["o_ghe"], a["camera"]) for a in now["theo_khu"]] == [(k, 6, 6, 6, 6) for k in area]

    heads = settle(client, match).json()["da_chot"]
    assert [(h["khu"], h["total"], h["chosen"]) for h in heads] == [(k, 6, "camera") for k in area]
    with db.session() as s:
        crowd = s.scalars(select(db.Audience).where(db.Audience.headcount_id == heads[0]["id"])).all()
        labels = {i.idx: (i.block, i.row, i.number) for i in s.scalars(select(db.Seat).where(db.Seat.version_id == heads[0]["version_id"]))}
        assert {labels[p.seat] for p in crowd} == {(g["khoi"], g["hang"], g["so_ghe"]) for g in plan["ghe"][:6]}
        assert sorted(p.person_group for p in crowd if p.mate is not None) == ["adult", "assisted"]

    scenario = client.post(f"stand-versions/{heads[0]['version_id']}/scenarios", json={"name": "Thử", "headcount_id": heads[0]["id"]})
    assert scenario.status_code == 200, scenario.text
    option = client.post(f"scenarios/{scenario.json()['id']}/runs", json={"mode": "nearest", "repeats": 1})
    assert option.status_code == 202, option.text
    wait(client, option.json()["id"])
    client.cookies.clear()  # noi gui khong dang nhap, chi co khoa doc
    got = call(client, match, "GET", "ket-qua", key=match["khoa_doc"]).json()
    assert [g["khu"] for g in got] == list(area)
    one = got[0]["kich_ban"][0]["phuong_an"][0]
    assert one["so_nguoi"] == 6 and one["luot"][0]["con_lai"] == 0 and one["luot"][0]["thoi_gian"] > 0 and one["thoi_gian"]["trung_binh"] == one["luot"][0]["thoi_gian"]
    path = f"luot/{one['luot'][0]['id']}/chuyen-dong"
    assert call(client, match, "GET", path, key=match["khoa_doc"]).json()["frames"]
    assert call(client, match, "GET", "luot/khong-co/chuyen-dong", key=match["khoa_doc"]).status_code == 404


def test_keys(client, match, stands):  # noqa: F811
    other = client.post("dot-nhan", json={"ten": "Khác", "ngay": "2026-12-24"}, headers={"x-stand": stands["A"]}).json()
    for key in ("", "sai", other["khoa_ghi"], other["khoa_doc"]):
        assert call(client, match, "GET", "tinh-trang", key=key).status_code == 401
        assert call(client, match, "POST", "ve", {"dong": [GOOD]}, key).status_code == 401
    assert call(client, {"id": "khong-co"}, "GET", "tinh-trang", key="sai").status_code == 401
    for method, path, body in (("PUT", "ve", {"dong": [GOOD]}), ("POST", "ve", {"dong": [GOOD]}), ("POST", "su-kien", {"dong": [event("V1", "vao_ghe", "24T19:00")]}),
                               ("POST", "camera", {"dong": [{}]}), ("POST", "kiem-tra", {"ve": [GOOD]})):
        assert call(client, match, method, path, body, match["khoa_doc"]).status_code == 403, path
    for path in ("tinh-trang", "mat-bang", "ket-qua"):
        assert call(client, match, "GET", path, key=match["khoa_doc"]).status_code == 200
    fresh = client.post(f"dot-nhan/{match['id']}/khoa/ghi").json()["khoa_ghi"]
    assert call(client, match, "POST", "ve", {"dong": [GOOD]}).status_code == 401
    assert call(client, match, "POST", "ve", {"dong": [GOOD]}, fresh).status_code == 200
    login(client, "viewer")
    assert client.post("dot-nhan", json={"ten": "A", "ngay": "2026-12-24"}).status_code == 403
    assert client.post(f"dot-nhan/{match['id']}/khoa/ghi").status_code == 403 and settle(client, match).status_code == 403
    assert not any(k in client.get("dot-nhan").text for k in ("salt", "key", fresh))
    login(client, "engineer")
    assert client.post(f"dot-nhan/{match['id']}/dong").json()["dong_luc"]
    assert call(client, match, "POST", "ve", {"dong": [GOOD]}, fresh).status_code == 409
    assert call(client, match, "GET", "tinh-trang", key=fresh).status_code == 200


def test_after_midnight(client, match):  # noqa: F811
    send(client, match, "ve", [GOOD, GOOD | {"ma_ve": "V2", "so_ghe": 2}], "PUT")
    log = [event("V1", "quet_ve", "24T23:10:00", diem="C1"), event("V1", "vao_ghe", "24T23:20:00"), event("V1", "roi_ghe", "25T00:05:10"),
           event("V2", "quet_ve", "24T23:11:00"), event("V2", "vao_ghe", "24T23:30:10"), event("V2", "roi_ghe", "24T23:30:40"), event("V2", "vao_ghe", "25T00:10:00")]
    send(client, match, "su-kien", log[::-1])  # toi nguoc thu tu
    one = state(client, match)["theo_khu"][0]
    assert (one["o_ghe"], one["roi_ghe"]) == (1, 1) and state(client, match)["su_kien_moi_nhat"] == "00:10:00 ngày 25/12"
    head = settle(client, match).json()["da_chot"][0]
    assert head["total"] == 2 and head["events"] == [23 * 60 + 20, 24 * 60 + 10] and not any("bỏ qua" in n for n in head["notes"])

    def seated(at):
        return sum(r["people"] for r in client.get(f"headcounts/{head['id']}/at/{at}").json()["rows"] if r["status"] == "trong_ghe")
    assert [seated(at) for at in ("23:19", "23:20", "23:30", "24:04", "24:05", "24:10")] == [0, 1, 1, 1, 0, 1]
    shot = client.post(f"headcounts/{head['id']}/snapshot", json={"at": "24:10", "name": "Sự cố"})
    assert shot.status_code == 200 and shot.json()["total"] == 1
    assert len(call(client, match, "GET", "ket-qua").json()) == 2  # lan chot tai mot thoi diem cung thuoc dot nay


def test_seat_change_cancel_and_resend(client, match):  # noqa: F811
    whole = [GOOD, GOOD | {"ma_ve": "V2", "so_ghe": 2}, GOOD | {"ma_ve": "V3", "so_ghe": 3}]
    assert send(client, match, "ve", whole, "PUT") == {"moi": 3} and send(client, match, "ve", whole, "PUT") == {"trung": 3}
    # V1 va V2 doi ghe cho nhau, V3 bi huy: gui lai ca danh sach
    assert send(client, match, "ve", [GOOD | {"so_ghe": 2}, GOOD | {"ma_ve": "V2"}], "PUT") == {"sua": 2, "huy": 1}
    assert (state(client, match)["ve"], state(client, match)["ve_huy"]) == (2, 1)
    assert send(client, match, "ve", whole, "PUT") == {"sua": 3} and state(client, match)["ve"] == 3  # V3 ban lai
    # sua tung ve
    assert send(client, match, "ve", [GOOD | {"so_ghe": 4, "cap_nhat": "2026-12-20T10:00:00+07:00"}]) == {"cu_hon": 1}
    assert send(client, match, "ve", [{"ma_ve": "V3", "trang_thai": "huy"}]) == {"sua": 1}
    early = GOOD | {"ma_ve": "V9", "so_ghe": 4, "cap_nhat": "2026-01-02T10:00:00+07:00"}
    late = early | {"so_ghe": 5, "cap_nhat": "2026-01-03T10:00:00+07:00"}
    assert send(client, match, "ve", [late, early]) == {"moi": 1, "cu_hon": 1} and send(client, match, "ve", [early]) == {"cu_hon": 1}
    # danh sach thieu V9 roi gui lai co V9, gio cap nhat van nhu cu: ve phai song lai
    send(client, match, "ve", whole, "PUT")
    assert send(client, match, "ve", [*whole, late], "PUT") == {"trung": 3, "sua": 1} and state(client, match)["ve"] == 4
    # ban ve cua ghe dang co nguoi: nhan, nhung bao phai sua va khong cho chot
    send(client, match, "ve", [GOOD | {"ma_ve": "V5"}])
    send(client, match, "su-kien", [event("V1", "quet_ve", "24T18:00")])
    assert state(client, match)["can_sua"] == ["Khối 1, hàng 1, ghế 1 đang có hai vé"]
    assert settle(client, match).status_code == 422 and "hai vé" in settle(client, match).json()["detail"]
    send(client, match, "ve", [{"ma_ve": "V5", "trang_thai": "huy"}])
    assert settle(client, match).status_code == 200


def test_camera_can_be_corrected(client, match):  # noqa: F811
    row = {"loi_ra": "A-1", "tu": "2026-12-24T19:00:00+07:00", "den": "2026-12-24T19:15:00+07:00", "vao": 50, "ra": 1}
    assert send(client, match, "camera", [row, row | {"loi_ra": "B-1"}]) == {"moi": 2}
    assert send(client, match, "camera", [row | {"vao": 40, "tu": "2026-12-24T12:00:00Z"}]) == {"sua": 1}  # cung mot luc, viet theo gio quoc te
    assert [a["camera"] for a in state(client, match)["theo_khu"]] == [39, None, 49]
    send(client, match, "camera", [row | {"tu": "2026-12-24T19:10:00+07:00"}])
    assert "chồng lên" in state(client, match)["can_sua"][0]
    send(client, match, "camera", [row | {"tu": "2026-12-24T19:10:00+07:00", "vao": 0, "ra": 0}])
    assert state(client, match)["can_sua"] == []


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
        send(client, match, "ve", [GOOD, GOOD | {"ma_ve": "V2", "so_ghe": 2}])
        send(client, match, "su-kien", [event("V1", "quet_ve", "24T18:00"), event("V2", "quet_ve", "24T18:01")])
        command.show(client, match["id"], match["khoa_doc"], said.append)
        assert "  khu A: 2 vé, 2 đã vào, 0 ở ghế, 0 rời ghế" in said
        command.settle(client, match["id"], "Chốt", said.append)
        assert "Khu A: 2 người, lấy theo vé" in said and "Chưa có ai vào: khu VIP, B" in said
        option, = command.play(client, match["id"], 1, said.append)
        assert wait(client, option)["runs"][0]["status"] == "done"
        # camera dem gap doi so ve: khong tu chon, noi ro cho nguoi truc
        send(client, match, "camera", [{"loi_ra": "A-1", "tu": "2026-12-24T18:00:00+07:00", "den": "2026-12-24T19:00:00+07:00", "vao": 4, "ra": 0}])
        assert not command.settle(client, match["id"], "Lần 2", said.append)[0]["chosen"] and "CHƯA CHỐT" in " ".join(said)
        assert command.play(client, match["id"], 1, said.append) == []
        assert match["khoa_ghi"] in said[0]
    finally:
        del client.headers["x-stand"]


def test_camera_set_to_zero_does_not_block_the_count(client, match):  # noqa: F811
    """Gui nham camera thi chi sua ve 0 duoc, khong xoa duoc. Sua xong phai chot duoc theo ve."""
    send(client, match, "ve", [GOOD])
    send(client, match, "su-kien", [event("V1", "quet_ve", "24T18:00")])
    row = {"loi_ra": "A-1", "tu": "2026-12-24T19:00:00+07:00", "den": "2026-12-24T19:15:00+07:00", "vao": 50, "ra": 0}
    send(client, match, "camera", [row])
    send(client, match, "camera", [row | {"vao": 0}])
    head = settle(client, match).json()["da_chot"][0]
    assert (head["total"], head["chosen"], head["camera"]) == (1, "tickets", None)


def test_wrong_shape_is_never_called_good(client, match):  # noqa: F811
    """Gui thu nham dang ma tra ve dat thi nguoi gui tuong du lieu da dung."""
    def said(path, body, method="POST"):
        r = call(client, match, method, path, body)
        assert r.status_code == 422, r.text
        return r.json()["detail"]
    assert "chỉ có: ve, su_kien, camera" in said("kiem-tra", {"dong": [GOOD]}) and "ít nhất một dòng" in said("kiem-tra", {})
    assert "sukien" in said("kiem-tra", {"ve": [GOOD], "sukien": []})
    assert '{"dong": [...]}' in said("ve", [GOOD], "PUT") and "ít nhất một dòng" in said("su-kien", {"dong": []})
    assert "tối đa 10000 dòng" in said("su-kien", {"dong": [{}] * 10_001}) and "tên cột" in said("ve", {"dong": ["V1"]})
    assert call(client, match, "POST", "kiem-tra", {"ve": [GOOD], "su_kien": None}).json()["dat"]


def test_whole_numbers_written_with_a_point(client, match):  # noqa: F811
    assert send(client, match, "ve", [GOOD | {"khoi": 1.0, "so_ghe": "1"}]) == {"moi": 1} and send(client, match, "ve", [GOOD]) == {"trung": 1}
    assert call(client, match, "POST", "ve", {"dong": [GOOD | {"khoi": 1.5}]}).status_code == 422


@pytest.mark.parametrize("path, row, column, reason", [
    ("ve", {"so_ghe": 999}, "so_ghe", "không có ghế khối 1, hàng 1, ghế 999"), ("ve", {"so_ghe": "x"}, "so_ghe", "số nguyên"),
    ("ve", {"khoi": None}, "khoi", "để trống"), ("ve", {"khu": "VIP"}, "khu", "thuộc khu A"), ("ve", {"hang_ve": "vip"}, "hang_ve", "hạng thuong"),
    ("ve", {"loai_ve": "em_be"}, "loai_ve", "nguoi_lon"), ("ve", {"ma_ve": " "}, "ma_ve", "1 đến 64"), ("ve", {"ho_tro": ["x"]}, "ho_tro", "chữ hoặc số"),
    ("ve", {"cap_nhat": "2099-01-01T00:00:00Z"}, "cap_nhat", "tương lai"),
    ("su-kien", {"thoi_gian": "19:05"}, "thoi_gian", "không phải ngày giờ"), ("su-kien", {"thoi_gian": "2026-12-24T19:05:00"}, "thoi_gian", "thiếu múi giờ"),
    ("su-kien", {"thoi_gian": "2026-12-20T19:05:00+07:00"}, "thoi_gian", "ngoài thời gian"), ("su-kien", {"loai": "qua_cong"}, "loai", "quet_ve"),
    ("camera", {"loi_ra": "1"}, "loi_ra", "A-1"), ("camera", {"den": "2026-12-24T18:00:00+07:00"}, "den", "phải sau"), ("camera", {"vao": -1}, "vao", "số nguyên")])
def test_wrong_rows_come_back_with_the_reason(client, match, path, row, column, reason):  # noqa: F811
    good = {"ve": GOOD, "su-kien": event("V1", "quet_ve", "24T19:00"),
            "camera": {"loi_ra": "A-1", "tu": "2026-12-24T19:00:00+07:00", "den": "2026-12-24T19:15:00+07:00", "vao": 1, "ra": 0}}[path]
    r = call(client, match, "POST", path, {"dong": [good | row, good]})
    assert r.status_code == 200 and r.json()["moi"] == 1, r.text  # dong dung van duoc nhan
    assert [(e["dong"], e["cot"]) for e in r.json()["loi"]] == [(1, column)] and reason in r.json()["loi"][0]["ly_do"]
    assert call(client, match, "POST", path, {"dong": [good | row]}).status_code == 422
    if path == "ve":
        whole = call(client, match, "PUT", path, {"dong": [GOOD | {"ma_ve": "V7", "so_ghe": 2}, good | row]})
        assert whole.status_code == 422 and whole.json()["loi"][0]["dong"] == 2 and state(client, match)["ve"] == 1


def test_whole_list_reports_every_problem_at_once(client, match):  # noqa: F811
    rows = [GOOD, GOOD | {"ma_ve": "V2"}, GOOD | {"so_ghe": 3}, GOOD | {"ma_ve": "V4", "hang": 99, "loai_ve": "x"}]
    got = call(client, match, "PUT", "ve", {"dong": rows}).json()
    assert [(e["dong"], e["cot"]) for e in got["loi"]] == [(3, "ma_ve"), (4, "loai_ve"), (2, "so_ghe")] and not got["da_ghi"]
    lost = call(client, match, "PUT", "ve", {"dong": [GOOD | {"ma_ve_di_kem": "V8"}]})
    assert lost.status_code == 422 and lost.json()["loi"][0]["cot"] == "ma_ve_di_kem"
    assert call(client, match, "PUT", "ve", {"dong": []}).status_code == 422 and state(client, match)["ve"] == 0


def test_unknown_columns_are_named_not_refused(client, match):  # noqa: F811
    assert send(client, match, "ve", [GOOD | {"ghi_chu": "abc", "ho_ten": "Khách Bí Mật"}]) == {"moi": 1, "cot_bo_qua": ["ghi_chu", "ho_ten"]}
    send(client, match, "su-kien", [event("V1", "quet_ve", "24T18:00")])
    with db.session() as s:
        kept = s.scalars(select(db.IntakeRow).where(db.IntakeRow.intake_id == match["id"])).all()
        text = " ".join(r.key + json.dumps(r.body, ensure_ascii=False) for r in kept)
        assert len(kept) == 2 and "Bí Mật" not in text and not re.search(r"\bV1\b", text)
        item = s.get(db.Intake, match["id"])
        assert not {match["khoa_ghi"], match["khoa_doc"]} & {item.write_key, item.read_key}


def test_families_and_tickets_without_seats(client, match):  # noqa: F811
    child = {"loai_ve": "tre_em", "ma_ve_di_kem": "V1"}
    send(client, match, "ve", [GOOD, GOOD | child | {"ma_ve": "V2", "so_ghe": 2}, GOOD | child | {"ma_ve": "V3", "so_ghe": 3},
                               GOOD | {"ma_ve": "V4", "so_ghe": 4, "ma_ve_di_kem": "V5"}, GOOD | {"ma_ve": "V5", "so_ghe": 5}], "PUT")
    assert settle(client, match).status_code == 422  # chua co su kien nao
    send(client, match, "su-kien", [event(c, "quet_ve", "24T18:00") for c in ("V1", "V2", "V3", "V4", "LA")])
    send(client, match, "ve", [{"ma_ve": "V5", "trang_thai": "huy"}])
    assert state(client, match)["vao_san_khong_co_ve"] == 1
    got = settle(client, match).json()
    notes = " ".join(got["da_chot"][0]["notes"])
    assert got["chua_co_nguoi"] == ["VIP", "B"] and got["da_chot"][0]["total"] == 4
    assert all(t in notes for t in ("1 vé đi kèm một người đã có cặp", "1 vé đi kèm một vé đã hủy", "1 mã trong sự kiện"))


def test_same_rows_sent_at_once(client, match):  # noqa: F811
    rows = [event(f"V{n}", "quet_ve", "24T18:00") for n in range(300)]
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(lambda _: call(client, match, "POST", "su-kien", {"dong": rows}), range(8)))
    assert [r.status_code for r in got] == [200] * 8, [r.text for r in got if r.status_code != 200][:1]
    assert sum(r.json()["moi"] for r in got) == 300 == state(client, match)["su_kien"]


def test_new_drawing_needs_a_new_intake(client, stands, match):  # noqa: F811
    send(client, match, "ve", [GOOD], "PUT")
    send(client, match, "su-kien", [event("V1", "quet_ve", "24T18:00")])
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

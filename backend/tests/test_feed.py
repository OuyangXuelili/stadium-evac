"""Nhan du lieu tran dau qua API: cung ket qua voi nop CSV, gui lai khong tinh them, chi khoa dung moi gui duoc."""
from concurrent.futures import ThreadPoolExecutor
from random import Random

import pytest
from sqlalchemy import select

import db
from scripts.send_match import KINDS, play
from services import headcount as counting

from .test_api import client, engineer, login  # noqa: F401
from .test_product import product, stand  # noqa: F401


@pytest.fixture(scope="module")
def sample(client, product):  # noqa: F811
    login(client, "engineer")
    files = {k: client.get(f"headcounts/sample/{k}.csv").content for k in KINDS}
    whole = {k: counting.rows(k, files[k], ("hang_ve",)) for k in KINDS}
    return files, {k: [{c: int(v) if c in ("khoi", "hang", "ghe", "vao", "ra") else v for c, v in r.items()} for r in whole[k]] for k in KINDS}


@pytest.fixture
def feed(client, product):  # noqa: F811
    r = client.post("feeds", json={"name": "Trận"})
    assert r.status_code == 200, r.text
    return r.json()


def send(client, feed, kind, rows, key=None):  # noqa: F811
    return client.post(f"feeds/{feed['id']}/{kind}", json={"rows": rows}, headers={"X-Device-Key": key or feed["keys"][kind]})


def saved(headcount):
    """Moi dong da luu cua mot lan chot, bo ma cua lan chot."""
    with db.session() as s:
        return {t.__tablename__: sorted((tuple(v for k, v in r._mapping.items() if k != "headcount_id") for r in s.execute(
            select(*t.__table__.columns).where(t.headcount_id == headcount))), key=repr)
            for t in (db.Ticket, db.TicketEvent, db.CameraCount, db.Audience)}


def test_api_gives_the_same_result_as_csv(client, sample, feed):  # noqa: F811
    files, rows = sample
    by_file = client.post("headcounts", data={"name": "CSV", "source": "files"}, files=files).json()
    assert send(client, feed, "tickets", rows["tickets"]).json()["new"] == len(rows["tickets"])
    for kind in KINDS[1:]:  # toi khong dung thu tu, chia nhieu luot, luot nao cung gui hai lan
        mixed = Random(1).sample(rows[kind], len(rows[kind]))
        for i in range(0, len(mixed), 40):
            part = mixed[i:i + 40]
            assert send(client, feed, kind, part).json() == {"received": len(part), "new": len(part), "duplicate": 0, "conflict": []}
            assert send(client, feed, kind, part).json() == {"received": len(part), "new": 0, "duplicate": len(part), "conflict": []}
    by_api = client.post(f"feeds/{feed['id']}/headcounts", json={"name": "API"}).json()
    same = ("sold", "scanned", "camera", "chosen", "groups", "total", "events", "notes")
    assert {k: by_api[k] for k in same} == {k: by_file[k] for k in same} and by_api["source"] == "api"
    a, b = saved(by_api["id"]), saved(by_file["id"])
    assert a == b and all(a.values())
    for at in ("18:40", "20:20"):
        assert client.get(f"headcounts/{by_api['id']}/at/{at}").json() == client.get(f"headcounts/{by_file['id']}/at/{at}").json()
    assert client.post(f"headcounts/{by_api['id']}/snapshot", json={"at": "20:20", "name": "Sự cố"}).status_code == 200


def test_only_the_right_key_can_send(client, feed, sample):  # noqa: F811
    gate = sample[1]["gate"][:1]
    other = client.post("feeds", json={"name": "Trận khác"}).json()
    for key in ("sai", feed["keys"]["camera"], other["keys"]["gate"]):
        assert send(client, feed, "gate", gate, key).status_code == 401
    assert client.post(f"feeds/{feed['id']}/gate", json={"rows": gate}).status_code == 401
    assert send(client, {"id": "khong-co"}, "gate", gate, "sai").status_code == 401
    fresh = client.post(f"feeds/{feed['id']}/keys/gate").json()["key"]
    assert send(client, feed, "gate", gate).status_code == 401 and send(client, feed, "gate", gate, fresh).status_code == 200
    assert not any(k in client.get(f"feeds/{feed['id']}").text for k in ("salt", "keys", fresh))
    login(client, "viewer")
    assert client.post("feeds", json={"name": "A"}).status_code == 403
    assert client.post(f"feeds/{feed['id']}/keys/gate").status_code == 403
    login(client, "engineer")
    assert client.post(f"feeds/{feed['id']}/close").json()["closed"]
    assert send(client, feed, "gate", gate, fresh).status_code == 409


def test_wrong_rows_are_refused(client, feed):  # noqa: F811
    good = {"ma_ve": "A", "khoi": 1, "hang": 1, "ghe": 1, "loai_ve": "nguoi_lon"}
    assert client.post(f"feeds/{feed['id']}/headcounts", json={"name": "Sớm"}).status_code == 422
    assert send(client, feed, "tickets", [good]).json()["new"] == 1
    taken = send(client, feed, "tickets", [good | {"ma_ve": "B"}])
    assert taken.status_code == 422 and "Vé thứ 1" in taken.json()["detail"] and "đã có vé" in taken.json()["detail"]
    assert send(client, feed, "tickets", [good | {"ma_ve": "C", "ghe": 999}]).status_code == 422
    assert send(client, feed, "tickets", [good | {"ghe": 2}]).json()["conflict"] == [0]
    assert client.post(f"feeds/{feed['id']}/headcounts", json={"name": "Chưa ai vào"}).status_code == 422
    for kind, row in (("gate", {"ma_ve": "A", "gio": "25:00"}), ("gate", {"ma_ve": "", "gio": "18:00"}), ("tickets", good | {"ho_ten": "X"}),
                      ("camera", {"gio": "18:00", "loi_ra": "99", "vao": 1, "ra": 0}), ("events", {"ma_ve": "A", "su_kien": "ngu", "gio": "18:00"})):
        assert send(client, feed, kind, [row]).status_code == 422, row
    assert send(client, feed, "gate", []).status_code == 422
    # roi ghe khi chua ngoi: bo dong do, van chot duoc
    send(client, feed, "gate", [{"ma_ve": "A", "cong": "C1", "gio": "18:00"}, {"ma_ve": "LA", "cong": "C1", "gio": "18:00"}])
    send(client, feed, "events", [{"ma_ve": "A", "su_kien": "roi_ghe", "gio": "18:05"}, {"ma_ve": "A", "su_kien": "vao_ghe", "gio": "18:09"}])
    now = client.get(f"feeds/{feed['id']}").json()
    assert (now["sold"], now["inside"], now["unknown"], now["seated"], now["left"], now["camera"]) == (1, 1, 1, 1, 0, None)
    head = client.post(f"feeds/{feed['id']}/headcounts", json={"name": "Một người"}).json()
    assert head["total"] == 1 and any("1 sự kiện trái thứ tự" in n for n in head["notes"])


def test_ticket_codes_are_not_stored(client, feed):  # noqa: F811
    send(client, feed, "tickets", [{"ma_ve": "MA-VE-BI-MAT", "khoi": 1, "hang": 1, "ghe": 1, "loai_ve": "nguoi_lon"}])
    send(client, feed, "gate", [{"ma_ve": "MA-VE-BI-MAT", "cong": "C1", "gio": "18:00"}])
    with db.session() as s:
        kept = s.scalars(select(db.FeedRow).where(db.FeedRow.feed_id == feed["id"])).all()
        assert len(kept) == 2 and not any("BI-MAT" in r.key + str(r.body) for r in kept)
        assert not set(feed["keys"].values()) & set(s.get(db.Feed, feed["id"]).keys.values())


def test_two_devices_send_the_same_rows_at_once(client, feed, sample):  # noqa: F811
    gate = sample[1]["gate"]
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(lambda _: send(client, feed, "gate", gate), range(8)))
    assert [r.status_code for r in got] == [200] * 8, [r.text for r in got if r.status_code != 200][:1]
    assert sum(r.json()["new"] for r in got) == len(gate) == client.get(f"feeds/{feed['id']}").json()["rows"]["gate"]


def test_match_simulator(client, product):  # noqa: F811
    lines = []
    last, head = play(client, "Giả lập", say=lines.append)
    assert last["sold"] == 87 and last["inside"] == 84 and last["camera"] == 83 and head["total"] == 83
    assert len(set(lines)) > 5 and "gửi lặp" in lines[-1]

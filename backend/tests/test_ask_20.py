"""20 cau thu cua agent. Dap an tinh lai tu file CSV va tu so da nap, khong goi lai chinh ham dang thu.
Khi noi mo hinh ngon ngu thi dung lai dung danh sach nay de hoi bang loi."""
import csv
import io
import os
from collections import Counter

import pytest

import db
from agent import ask
from runs.request import CORE
from workflow import Workflow

from .test_api import client, engineer, login  # noqa: F401
from .test_product import product  # noqa: F401

NEAREST = [100, 110, 120, 105, 115, 108, 112, 118, 104, 109]
PLAN = [t - 5 for t in NEAREST]
SPOT = {"place": "loi 1", "wait": 40.0, "queue": 9, "lasting": 12.0, "stuck": 0, "flow": 1.0, "last": 90.0, "at": [1, 2]}


@pytest.fixture(scope="module", autouse=True)
def quiet():
    """Khong mo mo phong: ket qua trong bai nay la so dat san."""
    old = os.environ.get("EVAC_WORKERS")
    os.environ["EVAC_WORKERS"] = "0"
    yield
    os.environ.pop("EVAC_WORKERS") if old is None else os.environ.update(EVAC_WORKERS=old)


def finish(option_id, times):
    with db.session() as s:
        for run, t in zip(sorted(s.query(db.Run).filter_by(option_id=option_id), key=lambda r: r.seed), times, strict=True):
            run.status, run.remaining, run.engine_version = "done", 0, CORE
            run.summary = {"total_time": t, "remaining": 0, "groups": {}, "areas": {}, "hotspots": [SPOT]}
        s.commit()


@pytest.fixture(scope="module")
def truth(client, product, quiet):  # noqa: F811
    login(client, "engineer")
    files = {k: client.get(f"headcounts/sample/{k}.csv").content for k in ("tickets", "gate", "camera", "events")}
    match = client.post("headcounts", data={"name": "Trận", "source": "files"}, files=files).json()
    full = client.post("headcounts", data={"name": "Kín", "source": "full"}).json()
    post = lambda name, head, blocked: client.post(f"stand-versions/{product['version_id']}/scenarios", json={  # noqa: E731
        "name": name, "blocked": blocked, "headcount_id": head["id"]}).json()["id"]
    exits = list(product["layout"]["exits"])
    normal, closed = post("Ngày thường", full, []), post("Chặn một lối", match, exits[:1])
    for mode, times in (("nearest", NEAREST), ("plan", PLAN)):
        r = client.post(f"scenarios/{normal}/runs", json={"mode": mode, "repeats": 10})
        assert r.status_code == 202, r.text
        finish(r.json()["id"], times)
    few = client.post(f"scenarios/{closed}/runs", json={"mode": "nearest", "repeats": 3}).json()
    finish(few["id"], NEAREST[:3])
    read = lambda k: list(csv.DictReader(io.StringIO(files[k].decode("utf-8-sig"))))  # noqa: E731
    state = {}
    for e in sorted(read("events"), key=lambda e: e["time"]):
        if e["time"] <= "20:20" and e["event_type"] in ("seat_enter", "seat_leave"):
            state[e["ticket_id"]] = e["event_type"]
    seats = len(product["layout"]["seats"])
    guests = list(csv.DictReader(io.StringIO(client.get(f"scenarios/{closed}/guests.csv").content.decode("utf-8-sig"))))
    return {"exits": exits, "seats": seats, "sold": len(read("tickets")), "in": len({r["ticket_id"] for r in read("gate")}),
            "camera": match["camera"], "here": Counter(state.values()), "guests": guests, "match": match}


# (cau hoi, ham, tham so, lay so tu ket qua, dap an doc lap)
QUESTIONS = [
    ("Khu này có bao nhiêu ghế?", "stand", {}, lambda r: r["seats"], lambda t: t["seats"]),
    ("Khu này có những lối ra nào?", "stand", {}, lambda r: r["exits"], lambda t: t["exits"]),
    ("Phải ra hết trong bao lâu?", "stand", {}, lambda r: r["limit_seconds"], lambda t: 300),
    ("Có bao nhiêu kịch bản?", "scenarios", {}, lambda r: len(r["scenarios"]), lambda t: 2),
    ("Kịch bản Chặn một lối chặn lối nào?", "scenarios", {}, lambda r: next(s for s in r["scenarios"] if s["name"] == "Chặn một lối")["blocked_exits"], lambda t: t["exits"][:1]),
    ("Ngày thường, khán giả tự đi thì trung bình ra hết sau bao lâu?", "result", {"scenario": "Ngày thường"}, lambda r: r["total_seconds"]["mean"], lambda t: 110.1),
    ("Lượt chậm nhất của Ngày thường là bao nhiêu?", "result", {"scenario": "Ngày thường"}, lambda r: r["total_seconds"]["max"], lambda t: 120),
    ("Ngày thường có đạt không?", "result", {"scenario": "Ngày thường"}, lambda r: r["verdict"], lambda t: "đạt"),
    ("Chặn một lối có đạt không?", "result", {"scenario": "Chặn một lối"}, lambda r: r["verdict"], lambda t: "chưa kết luận, chưa đủ số lượt"),
    ("Đi theo phiếu có nhanh hơn tự đi không?", "compare", {"scenario": "Ngày thường"}, lambda r: r["conclusion"], lambda t: "theo phiếu nhanh hơn ở mọi cặp lượt"),
    ("Đi theo phiếu nhanh hơn bao nhiêu giây?", "compare", {"scenario": "Ngày thường"}, lambda r: r["seconds_saved_by_second"]["mean"], lambda t: 5),
    ("Chặn một lối thì đi theo phiếu mất bao lâu?", "result", {"scenario": "Chặn một lối", "mode": "plan"}, lambda r: r["about"], lambda t: "chưa có"),
    ("Kịch bản Cháy mất bao lâu?", "result", {"scenario": "Cháy"}, lambda r: r["about"], lambda t: "chưa có"),
    ("Ngày thường ùn ở đâu, xếp hàng dài nhất bao nhiêu người?", "crowding", {"scenario": "Ngày thường"}, lambda r: r["places"][0]["longest_queue_people"], lambda t: 9),
    ("Trận bán bao nhiêu vé, bao nhiêu người đã vào?", "audience", {"name": "Trận"}, lambda r: (r["sold"], r["scanned"], r["camera"]), lambda t: (t["sold"], t["in"], t["camera"])),
    ("Lúc 20:20 bao nhiêu người ở ghế, bao nhiêu đã rời ghế?", "audience_at", {"name": "Trận", "at": "20:20"}, lambda r: (r["in_seat"], r["left_seat"]), lambda t: (t["here"]["seat_enter"], t["here"]["seat_leave"])),
    ("Lúc 20:20 của lần chốt Kín có ai ở ghế?", "audience_at", {"name": "Kín", "at": "20:20"}, lambda r: r["about"], lambda t: "chưa có"),
    ("Chặn một lối thì mỗi lối còn lại nhận bao nhiêu người?", "exits", {"scenario": "Chặn một lối"}, lambda r: (r["by_exit"], r["need_staff"]),
     lambda t: (dict(Counter(g["suggested_exit"] for g in t["guests"] if not g["staff_escort"])), sum(g["staff_escort"] == "yes" for g in t["guests"]))),
    ("Tạo giúp kịch bản chặn lối cuối với khán giả của Trận", "draft", {"name": "Thử", "audience": "Trận", "blocked": "CUOI"}, lambda r: (r["needs_confirmation"], r["scenario"]["blocked"]), lambda t: (True, t["exits"][-1:])),
    ("Tạo giúp kịch bản chặn lối Z9", "draft", {"name": "Thử", "audience": "Trận", "blocked": ["Z9"]}, lambda r: r["about"], lambda t: "chưa có"),
]


def test_twenty_answers(client, truth):  # noqa: F811
    assert len(QUESTIONS) == 20
    from sqlalchemy import select
    wrong = []
    with db.session() as s:
        member = s.scalar(select(db.Member).join(db.User, db.User.id == db.Member.user_id).where(db.User.email == "engineer@example.org"))
        w = Workflow(s, member)
        before = s.query(db.Scenario).count()
        for text, tool, given, pick, answer in QUESTIONS:
            given = {k: truth["exits"][-1:] if v == "CUOI" else v for k, v in given.items()}
            got, want = pick(ask.call(w, tool, given)), answer(truth)
            if got != want:
                wrong.append((text, got, want))
        assert s.query(db.Scenario).count() == before and not s.new and not s.dirty  # agent khong ghi gi
        assert ask.call(w, "xoa_het", {})["about"] == ask.call(w, "result", {"x": 1})["about"] == "chưa có"
    assert not wrong, wrong


def test_guest_list_matches_the_engine(client, truth, product):  # noqa: F811
    rows = truth["guests"]
    key = next(s["id"] for s in client.get("scenarios").json() if s["name"] == "Chặn một lối")
    packed = client.get(f"scenarios/{key}/engine-input").json()
    assert len(rows) == len(packed["audience"]) + len(packed["waiting"]) == truth["match"]["total"]
    assert len({r["seat"] for r in rows}) == len(rows) and truth["exits"][0] not in {r["suggested_exit"] for r in rows}
    order = "?order=khuyet_tat&head_start=30"
    ranked = list(csv.DictReader(io.StringIO(client.get(f"scenarios/{key}/guests.csv{order}").content.decode("utf-8-sig"))))
    level = {r["seat"]: r["release_order"] for r in ranked}
    assert set(level.values()) == {"1", "2"} and all(level[r["companion_seat"]] == r["release_order"] for r in ranked if r["companion_seat"])
    assert all(r["release_order"] == "1" for r in ranked if r["group"] in ("assisted", "wheelchair"))
    login(client, "viewer")
    assert client.get(f"scenarios/{key}/guests.csv").status_code == 403

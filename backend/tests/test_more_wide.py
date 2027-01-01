"""Nhận: hai khu giả định đặt chung mặt bằng. Trả: kiểm tra ca người cần đi kèm, ca khu cháy ra trước, gói cho máy khác, và bảng kết luận đọc từ lượt đã xong."""
import json
import zipfile

import pytest

from db import Headcount, Option, Run
from runs.tier import TierInput, execute
from scripts.carry import TOP, bring
from scripts.conclude import conclude, text
from scripts.five import Change
from scripts.five_wide import bodies, queued
from scripts.more_wide import cases, packs, with_assisted
from workflow import Workflow

from .test_api import client, engineer  # noqa: F401
from .test_five import desk
from .test_five_wide import home, seated  # noqa: F401
from .test_tier_run import add, finish, venue  # noqa: F401


@pytest.mark.parametrize("total, percent", [(1560, 1), (951, 5), (90, 0.5)])
def test_shares_fill_every_seat(total, percent):
    found = with_assisted(total, percent)
    assert sum(found.values()) == total and found["assisted"] == max(1, round(total * percent / 100))


def test_cases_are_built_once(home):  # noqa: F811
    with desk() as w:
        w = Workflow(w.s, w.actor, home)
        made = cases(w, "B", {"kem", "truoc"}, [2.0, 10.0], [30.0, 60.0])
        assert len(made) == 4 and len({b.name for b in made}) == 4
        for body in made:
            assert not queued(w, body)
            w.run_tier(body)
            assert queued(w, body)
        few, many = (w.tier_request(b)["tier"]["areas"] for b in made[:2])
        needy = lambda areas: sum(p["group"] == "assisted" for a in areas for p in a["audience"])  # noqa: E731
        assert 0 < needy(few) < needy(many) and seated(w, made[0]) == seated(w, made[1])
        before = w.s.query(Headcount).count()
        cases(w, "B", {"kem"}, [2.0], [])
        assert w.s.query(Headcount).count() == before
        same = next(b for b in bodies(w, "B", Change()) if b[0] == 5)[3]["incident"]  # đúng chỗ cháy của KB-05
        assert all(b.first == ["B"] and b.needy_first and b.incident.model_dump()["left"] == same["left"] for b in made[2:])
        assert [b.head_start for b in made[2:]] == [30, 60]


def test_conclusion_reads_old_and_new_runs(client, venue):  # noqa: F811
    made = add(client, venue, name="KB-02, thử", shut=["A-1", "A-2"], share=1)
    assert made.status_code == 202, made.text
    done = finish(client, venue, made.json()["id"])
    with desk() as w:
        w = Workflow(w.s, w.actor, venue["headers"]["x-stand"])
        option = w.s.get(Option, done["id"])
        job = lambda: w.tier_job(option)  # noqa: E731
        head, new = conclude(option, job)
        run = option.runs[0]
        run.summary = {k: v for k, v in run.summary.items() if k != "zones"}  # lượt chạy trước khi có mục zones: đọc từ file chiếu
        _, old = conclude(option, job)
        assert head["runs"] == 1 and head["stuck"] == 0 and head["state"].startswith("Chưa kết luận")
        assert {r["block"]: round(r["people"]) for r in new} == {r["block"]: round(r["people"]) for r in old}
        assert all(d.startswith("B-") for r in new if r["block"].startswith("A-") for d, _ in r["exits"])
        for a, b in zip(new, old, strict=True):
            assert abs(dict(a["exits"]).get("B-1", 0) - dict(b["exits"]).get("B-1", 0)) < 0.05
        page = text(head, new)
        assert "| A-1 |" in page and "Chưa kết luận" in page


def test_packs_for_two_machines(home, tmp_path):  # noqa: F811
    """Mỗi máy một nửa seed, có chung một lượt nhỏ; máy này không còn lượt nào nằm chờ, và kết quả gửi về nạp được."""
    with desk() as w:
        w = Workflow(w.s, w.actor, home)
        other = w.run_tier(TierInput(name="Việc khác", share=0.05))["id"]
        made = packs(w, cases(w, "B", {"kem"}, [3.0], []), 4, tmp_path / "goi.zip", 2)
        assert [(f.name, n) for f, n in made] == [("goi-1.zip", 2), ("goi-2.zip", 2)]
        assert [r.status for r in w.s.get(Option, other).runs] == ["queued"]
        jobs = []
        for file, _ in made:
            with zipfile.ZipFile(file) as z:
                jobs.append({n.split("/")[-1]: json.loads(z.read(n)) for n in z.namelist() if n.startswith(f"{TOP}/viec/")})
        assert [j["00.json"]["seeds"] for j in jobs] == [[1, 3], [2, 4]] and jobs[0]["doi-chieu.json"] == jobs[1]["doi-chieu.json"]
        assert all(r.status == "canceled" for r in w.s.query(Run).filter_by(option_id=jobs[0]["00.json"]["option"]))
        twin = jobs[0]["doi-chieu.json"]
        film = tmp_path / "a.gz"
        found = execute(twin["request"], 0, tmp_path / "a.sqlite", film, lambda *_: None)
        for k, change in enumerate(({}, {}, {"total_time": 1.0})):
            with zipfile.ZipFile(tmp_path / f"kq{k}.zip", "w") as z:
                z.writestr("doi-chieu-0.kq.json", json.dumps({**{x: twin[x] for x in ("option", "input_hash", "core")}, "seed": 0, "summary": found | change, "machine": "thử"}))
                z.write(film, "doi-chieu-0.frames.json.gz")
        assert bring(w.s, tmp_path / "kq0.zip") == (1, [])
        w.s.flush()
        assert "cùng số" in bring(w.s, tmp_path / "kq1.zip")[1][0] and "KHÁC SỐ" in bring(w.s, tmp_path / "kq2.zip")[1][0]

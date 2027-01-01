"""Nhận: một kịch bản đã chạy xong bằng lõi cũ. Trả: kiểm tra gói chạy lại đúng đầu vào, đúng seed, và kết quả nạp về không đè lên số cũ."""
import argparse
import json
import zipfile

import pytest

from db import Option, Run
from runs.request import CORE
from runs.tier import TierInput, execute
from scripts.carry import TOP, bring
from scripts.rerun import chosen, packs
from workflow import Workflow

from .test_api import client, engineer  # noqa: F401
from .test_five import desk
from .test_five_wide import home  # noqa: F401
from .test_tier_run import venue  # noqa: F401


def read(file):
    with zipfile.ZipFile(file) as z:
        return {n.split("/")[-1]: json.loads(z.read(n)) for n in z.namelist() if n.startswith(f"{TOP}/viec/")}


def test_runs_are_written_as_code_and_seed():
    assert chosen("KB-01:6,KB-05:8,KB-01:2") == {"KB-01": [6, 2], "KB-05": [8]}
    for wrong in ("KB-09:1", "KB-01", "KB-01:x"):
        with pytest.raises(argparse.ArgumentTypeError):
            chosen(wrong)


def test_only_asked_runs_are_packed_and_old_numbers_stay(home, tmp_path):  # noqa: F811
    with desk() as w:
        w = Workflow(w.s, w.actor, home)
        for o in w.s.query(Option):  # bài khác có thể đã để lại kịch bản trùng mã
            o.request = o.request | {"label": "Khác"}
        keys = {}
        for code, shut in (("KB-01", []), ("KB-02", ["A-1"])):
            keys[code] = w.run_tier(TierInput(name=f"{code}, thử chạy lại", shut=shut, repeats=3))["id"]
            for r in w.s.get(Option, keys[code]).runs:
                r.status, r.engine_version = "done", "cu/0"
        w.s.flush()
        before = w.s.query(Run).count()

        [(file, runs)] = packs(w.s, {"KB-01": [3], "KB-02": [2]}, tmp_path / "thu.zip", 1)
        jobs = read(file)
        assert file.name == "thu.zip" and runs == ["KB-02 seed 2", "KB-01 seed 3"]
        assert [(j["option"], j["seeds"], j["core"]) for j in jobs.values()] == [(keys["KB-01"], [3], CORE), (keys["KB-02"], [2], CORE)]
        assert w.s.query(Run).count() == before  # không xếp thêm lượt nào ở máy này

        made = packs(w.s, {"KB-01": [1, 2, 3], "KB-02": [1, 2, 3]}, tmp_path / "goi.zip", 2)
        assert [len(r) for _, r in made] == [3, 3] and len({x for _, r in made for x in r}) == 6
        assert read(made[0][0])["doi-chieu.json"] == read(made[1][0])["doi-chieu.json"]
        assert not w.s.query(Run).filter(Run.status == "queued", Run.option_id == read(made[0][0])["doi-chieu.json"]["option"]).count()

        job = jobs["00.json"]  # nạp về: thêm lượt của lõi này, lượt lõi cũ cùng seed vẫn còn
        film = tmp_path / "a.gz"
        summary = execute(job["request"], 3, tmp_path / "a.sqlite", film, lambda *_: None)
        with zipfile.ZipFile(tmp_path / "kq.zip", "w") as z:
            z.writestr("00-3.kq.json", json.dumps({x: job[x] for x in ("option", "input_hash", "core")} | {"seed": 3, "summary": summary, "machine": "thử"}))
            z.write(film, "00-3.frames.json.gz")
        assert bring(w.s, tmp_path / "kq.zip") == (1, [])
        w.s.flush()
        w.s.expire_all()
        assert sorted(r.engine_version for r in w.s.get(Option, keys["KB-01"]).runs if r.seed == 3) == sorted([CORE, "cu/0"])
        [(_, again)] = packs(w.s, {"KB-01": [3], "KB-02": [2]}, tmp_path / "nua.zip", 1)
        assert again == ["KB-02 seed 2"]  # lượt đã có bằng lõi này thì thôi

        with pytest.raises(SystemExit, match="KB-03"):
            packs(w.s, {"KB-03": [3]}, tmp_path / "x.zip", 1)

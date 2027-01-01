"""Nhận: hai khu giả định chạy chung, giữ lại quỹ đạo gốc. Trả: kiểm tra số đọc từ file chiếu và số theo từng nhóm người khớp quỹ đạo gốc."""
import json
import sqlite3
from types import SimpleNamespace

import numpy as np
import pytest
from scipy.optimize import linear_sum_assignment

from evac.tier import prepare
from results.tracks import NEAR, OTHER, _cheapest, _match, _own_door, read
from runs.tier import TierInput, execute, joined
from workflow import Workflow

from .test_api import client  # noqa: F401
from .test_five import desk
from .test_tier_run import venue  # noqa: F401

FIRE = {"kind": "fire", "row_from": 2, "row_to": 3, "left": 3, "right": 5, "at": 5}


@pytest.fixture(scope="module", params=[{"shut": ["A-1", "A-2"]}, {"where": "A", "incident": FIRE, "first": ["A"], "head_start": 30}], ids=["sang-khu-ben", "chay"])
def ran(request, client, venue, tmp_path_factory):  # noqa: F811
    with desk() as w:
        ask = Workflow(w.s, w.actor, venue["headers"]["x-stand"]).tier_request(TierInput(name="Thử", **request.param))
    folder = tmp_path_factory.mktemp("phim")
    db, film = folder / "a.sqlite", folder / "a.json.gz"
    result = execute(ask, 1, db, film, lambda *_: None)
    _, used = prepare(joined(ask["tier"], 1)[0], np.random.default_rng(1), 1.0, ask["shut"])
    notes = json.loads(db.with_suffix(".json").read_text())
    with sqlite3.connect(db) as s:
        fps = float(s.execute("SELECT value FROM metadata WHERE key = 'fps'").fetchone()[0])
        last = {str(a): f / fps for a, f in s.execute("SELECT id, MAX(frame) FROM trajectory_data GROUP BY id")}
    return result, used, notes, last, film


def test_film_gives_back_who_left_where(ran):
    result, used, notes, last, film = ran
    got, stuck = read(film, used, result["remaining"]), {str(a) for a in notes["stuck"]}
    truth = [None if a in stuck else notes["goal"][a] for a in notes["zone"]]
    wrong = sum(g["exit"] != t for g, t in zip(got, truth, strict=True))
    assert wrong <= 0.02 * len(truth) and sum(g["exit"] is None for g in got) == result["remaining"]
    late = [abs(g["out"] - last[a]) for g, a in zip(got, notes["zone"])]
    assert np.quantile(late, 0.95) <= 3.0  # đọc lẫn hai người sát nhau thì giờ của họ đổi cho nhau, nên không dùng giờ của từng người


def test_people_are_split_the_same_way(ran):
    result, used, notes, _, _ = ran
    n = len(used.nguoi)
    assert sum(g["people"] for g in result["groups"].values()) == sum(sum(e.values()) for e in result["zones"].values()) == n
    assert sum(g["remaining"] for g in result["groups"].values()) == result["remaining"] == sum(e.get("chưa ra", 0) for e in result["zones"].values())
    assert result["pairs"]["count"] == len(notes["pairs"]) and result["groups"]["assisted"]["paired"] == result["groups"]["assisted"]["people"]
    out = {}
    for exits in result["zones"].values():
        for door, k in exits.items():
            out[door] = out.get(door, 0) + k
    assert {d: k for d, k in result["exits"].items() if k} == {d: k for d, k in out.items() if d != "chưa ra"}


def test_first_wave_has_the_burning_area_and_everyone_needing_help(ran):
    result, used, *_ = ran
    if "waves" not in result:
        assert not any(p.tre for p in used.nguoi)
        return
    needy = [p for p in used.nguoi if p.nhom == "assisted"]
    first = [p for p in used.nguoi if not p.tre]
    assert any(p.khu.startswith("B-") for p in needy) and all(not p.tre and not used.nguoi[p.di_cung].tre for p in needy)
    assert all(not p.tre for p in used.nguoi if p.khu.startswith("A-"))
    assert [w["wait"] for w in result["waves"]] == [0, 30] and result["waves"][0]["people"] == len(first)


def test_old_choice_keeps_its_input(client, venue):  # noqa: F811
    """Phương án tạo trước khi có mục needy_first vẫn khớp mã băm và vẫn chạy như lúc đó."""
    with desk() as w:
        w = Workflow(w.s, w.actor, venue["headers"]["x-stand"])
        body = TierInput(name="Cũ", where="A", incident=FIRE, first=["A"], head_start=30, needy_first=False)
        key = w.run_tier(body)["id"]
        option = w.tier_find(key)
        assert all("needy_first" not in a for a in option.request["tier"]["areas"]) and all("needy_first" not in a for a in w.tier_job(option)["tier"]["areas"])


def test_matching_survives_a_moved_name():
    """Người cuối danh sách được dời vào chỗ người vừa ra: vẫn nhận đúng từng người."""
    old = np.array([[float(3 * i), 0.0, 0] for i in range(8)])
    order = [0, 1, 7, 3, 4, 5, 6]  # người số 2 ra, người số 7 vào chỗ đó
    assert _match(old, old[order] + [0.2, 0, 0], np.where(np.arange(8) == 2, 0.0, 60.0)).tolist() == order


def test_someone_changing_area_is_not_counted_twice():
    """Một người bước sang khu bên đúng lúc ở khu đó có người ra: từng bị nhận ở cả hai khu, rồi về sau thiếu người."""
    old = np.array([[x, 0.0, 0] for x in (0.0, 3, 6, 20, 23, 26)])
    new = np.array([[x, 0.0, 0] for x in (0.1, 3.1, 20.1, 23.1, 6.9)])
    picked = _match(old, new, np.array([60.0, 60, 60, 60, 60, 0]), np.array([0, 0, 0, 1, 1, 1]), np.array([0, 0, 1, 1, 1]))
    assert picked.tolist() == [0, 1, 3, 4, 2]


def test_only_wheelchairs_use_the_door_of_their_bay():
    who = [SimpleNamespace(khu="A-1-trai-duoi", than=None), SimpleNamespace(khu="A-xe-lan-1", than=0.5), SimpleNamespace(khu="A-xe-lan-1", than=0.5)]
    far = np.array([[0.2, 0.0, 9.0], [0.0, 0.0, 9.0], [5.0, 8.0, 0.0]])  # cửa khoang chồng lên A-1; người cuối ra ở A-2
    assert np.argmin(_own_door(far, ["A-1", "A-xe-lan-1", "A-2"], who), axis=0).tolist() == [0, 1, 2]


def test_near_matching_is_the_cheapest_one():
    rng = np.random.default_rng(0)
    for n in (5, 60, 300):
        old = np.c_[rng.uniform(0, np.sqrt(n), (n, 2)), rng.integers(0, 3, n)]
        new = (old + np.c_[rng.normal(0, 0.3, (n, 2)), np.zeros(n)])[rng.permutation(n)[:n - 2]]
        gone = rng.uniform(0, 60, n)
        far = np.hypot(*(new[:, None, :2] - old[None, :, :2]).transpose(2, 0, 1))
        each = np.where(far > NEAR, 1e6, far) + OTHER * (new[:, None, 2] != old[None, :, 2]) - gone
        assert each[_cheapest(new, old, gone)].sum() == pytest.approx(each[linear_sum_assignment(each)].sum(), abs=1e-3)

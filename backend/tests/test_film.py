"""Hình chiếu trên web phải đúng từng người, từng khung với quỹ đạo gốc mà lõi ghi ra.

Nhận: một lượt một khu và một lượt cả khán đài, chạy bằng chính hàm của hàng đợi. Trả: báo sai khi vị trí, số người còn lại hoặc giây ra hết bị lệch."""
import gzip
import json
import sqlite3
from contextlib import closing
from types import SimpleNamespace

import numpy as np
import pytest

from db import DATA, session
from evac.layout.join import Part
from runs import jobs, tier
from runs.tier import TierInput
from workflow import Workflow

from .test_api import client, engineer  # noqa: F401
from .test_tier_run import venue  # noqa: F401

NEAR = 0.0071  # web làm tròn tới xentimét: lệch nhiều nhất nửa xentimét theo mỗi chiều


def engine_path(db) -> tuple[float, dict[int, np.ndarray]]:
    """(số khung mỗi giây, {khung: vị trí từng người theo thứ tự mã}), đọc thẳng từ file của lõi, không qua phần tính của web."""
    with closing(sqlite3.connect(db)) as c:
        fps = float(dict(c.execute("SELECT key, value FROM metadata"))["fps"])
        found = {}
        for frame, x, y in c.execute("SELECT frame, pos_x, pos_y FROM trajectory_data ORDER BY frame, id"):
            found.setdefault(frame, []).append((x, y))
    return fps, {f: np.array(p) for f, p in found.items()}


def read(film):
    with gzip.open(film, "rt", encoding="utf-8") as f:
        return json.load(f)


def same_crowd(shown, real) -> None:
    """Hai đám người trùng nhau, không kể thứ tự: xếp theo tọa độ thì hai người sát nhau có thể đổi chỗ, nên ghép người gần nhất."""
    assert len(shown) == len(real)
    if len(real):
        gap = np.linalg.norm(np.array(shown)[:, None] - real[None], axis=2)
        assert gap.min(axis=1).max() <= NEAR and gap.min(axis=0).max() <= NEAR


def check(shown: list, film_fps: float, db, done: dict) -> None:
    fps, real = engine_path(db)
    assert film_fps == fps / 2  # web giữ một nửa số khung
    for k, people in enumerate(shown):
        same_crowd(people, real.get(2 * k, np.empty((0, 2))))
    assert max(real) - 2 * (len(shown) - 1) in (0, 1)  # phim không dài hơn, không cụt hơn quỹ đạo
    if done["remaining"]:  # có người bị vật rơi chặn: phim dừng khi không còn ai ra được nữa, và phải còn đúng ngần ấy người
        assert len(shown[-1]) == done["remaining"]
        return
    last = max(k for k, people in enumerate(shown) if people) / film_fps
    assert 0 <= done["total_time"] - last <= 1  # người cuối biến khỏi hình đúng lúc lõi báo ra hết


def test_one_area_film_is_the_engine_path(tmp_path, monkeypatch):
    saved = {}
    monkeypatch.setattr(jobs, "save", lambda *_, **values: saved.update(values))
    spec = {"rows": 6, "aisles": 3, "seats_per_side": 4, "aisle_width": 1.2, "concourse_depth": 5, "doors": 3, "door_width": 1.2}
    request = {"spec": spec, "people": 100, "plan": None, "mode": "nearest", "blocked": ["1"]}
    jobs._execute("initial", "bai-thu-phim", "thu", request, 3, tmp_path / "run.sqlite")
    done, film = saved["summary"], read(DATA / "bai-thu-phim.frames.json.gz")
    shown = [[p[:2] for p in f] for f in film["frames"]]
    assert len(shown[0]) == 100 == done["evacuated"] + done["remaining"]
    check(shown, film["fps"], tmp_path / "run.sqlite", done)


FALLEN = {"where": "B", "incident": {"aisle": 2, "row_from": 3, "row_to": 4, "at": 8}, "led": True}


@pytest.mark.parametrize("more", [{"shut": ["A-1"]}, FALLEN], ids=["chan-loi", "vat-roi-led"])
def test_whole_stand_film_is_the_engine_path(tmp_path, client, venue, more):  # noqa: F811
    actor = SimpleNamespace(organization_id="initial", user_id="", role="engineer")
    with session() as s:
        request = Workflow(s, actor, venue["headers"]["x-stand"]).tier_request(TierInput(name="Thử phim", share=0.5, **more))
    done = tier.execute(request, 2, tmp_path / "run.sqlite", tmp_path / "phim.gz", lambda *_: None)
    film = read(tmp_path / "phim.gz")
    parts = {a["code"]: Part(a["code"], None, a["x"], a["y"], a["turn"]) for a in request["tier"]["areas"]}
    # tọa độ riêng của từng khu đưa về mặt bằng chung rồi mới so với lõi
    shown = [[parts[code].at(p[:2]) for code in parts for p in film["areas"][code][k]] for k in range(len(film["areas"]["A"]))]
    assert len(shown[0]) == done["people"]
    check(shown, film["fps"], tmp_path / "run.sqlite", done)

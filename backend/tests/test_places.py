"""Đặt nhiều chỗ cháy, vật rơi trên hình: bấm để thêm, bấm lại để bỏ, kéo để vẽ. Máy chủ phải nhận được mọi thứ đặt ra.
Mặt bằng là giả định, chỉ để thử."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from evac.layout.drawing import stand_from
from evac.analysis.hotspots import row_levels
from evac.incidents.incident import Incident, fallen_area
from evac.incidents.fire import Fire, fire_area
from stands.layout import describe_layout
from scenarios.situation import MAX_HAZARDS, each, hazard
from shapely import Point

from .test_incident import stand  # noqa: F401
from .test_stairwell import well_spec

SCRIPT = Path(__file__).parents[2] / "frontend" / "scripts" / "places.mjs"
pytestmark = pytest.mark.skipif(not shutil.which("node") or not (SCRIPT.parents[1] / "node_modules").is_dir(), reason="cần Node và thư viện của giao diện")


def play(stand, *steps):
    done = subprocess.run(["node", str(SCRIPT)], input=json.dumps({"layout": describe_layout(stand, list(stand.exits)), "steps": steps}, default=list).encode(), capture_output=True, timeout=120)
    assert not done.returncode, done.stderr.decode("utf-8", "replace")[-800:]
    return json.loads(done.stdout)


def built(stand, item):
    if item.get("kind") == "fire":
        return fire_area(stand, Fire(**{k: item[k] for k in ("left", "right", "row_from", "row_to", "at")}))
    return fallen_area(stand, Incident(item["aisle"], item["row_from"], item["row_to"], item["at"], side=item.get("side") or ""))


def test_press_adds_and_a_second_press_removes(stand):  # noqa: F811
    ys = row_levels(stand).tolist()
    (a, y), (b, z) = (stand.walkable.bounds[0] - 0.4, ys[2]), (stand.lanes[1] + 0.4, ys[4])
    one, two, less, none = play(stand, ("press", "fire", a, y), ("press", "fallen", b, z), ("press", "fallen", a, y), ("press", "fallen", b, z))
    assert one["names"] == ["Cháy 1"] and one["hazard"]["kind"] == "fire"  # một chỗ thì gửi như trước giờ
    assert two["names"] == ["Cháy 1", "Vật rơi 1"] and two["hazard"]["kind"] == "several"
    assert two["items"][1]["aisle"] == 2  # về lối bậc gần nhất
    assert less["names"] == ["Vật rơi 1"] and none["items"] == [] and none["hazard"] is None


def test_the_pressed_spot_is_inside_what_the_engine_blocks(stand):  # noqa: F811
    ys = row_levels(stand).tolist()
    left, _, right, _ = stand.walkable.bounds
    for x, y in ((left + 0.3, ys[0]), (right - 0.3, ys[-1]), (stand.lanes[1], ys[3])):
        (got,) = play(stand, ("press", "fire", x, y))
        assert built(stand, got["items"][0]).buffer(0.06).covers(Point(x, y))


def test_drag_gives_the_exact_box(stand):  # noqa: F811
    ys = row_levels(stand).tolist()
    x = stand.lanes[0]
    fire, both = play(stand, ("draw", "fire", [x + 3.2, ys[4]], [x + 0.2, ys[1]]), ("draw", "fallen", [x - 1, ys[0]], [x + 1, ys[1]]))
    assert [fire["items"][0][k] for k in ("row_from", "row_to")] == [2, 5]
    assert fire["items"][0]["left"] == pytest.approx(x + 0.2, abs=0.051) and fire["items"][0]["right"] == pytest.approx(x + 3.2, abs=0.051)
    assert both["items"][1] | {"at": 0} == {"aisle": 1, "row_from": 1, "row_to": 2, "at": 0}


@pytest.mark.parametrize("make", [None, well_spec])
def test_everything_placed_is_accepted_by_the_server(stand, make):  # noqa: F811
    here = stand_from(make()) if make else stand
    n = len(here.lanes)
    steps = [("add", "fire")] * 2 + [("add", "fallen")] * n + [("resize", i, size) for i in range(2) for size in (0, 2)] + [("resize", 2, 2)]
    for got in play(here, *steps):
        assert got["items"]
        for item, one in zip(each(hazard(got["hazard"])), got["items"], strict=True):
            assert item.at == one["at"] and built(here, one).area > 0


def test_no_more_than_the_server_takes(stand):  # noqa: F811
    ys = row_levels(stand).tolist()
    left = stand.walkable.bounds[0]
    small = [("draw", "fire", [left + 0.1 + 1.2 * i, ys[0]], [left + 1.2 + 1.2 * i, ys[0]]) for i in range(MAX_HAZARDS + 2)]
    assert len(play(stand, *small)[-1]["items"]) == MAX_HAZARDS

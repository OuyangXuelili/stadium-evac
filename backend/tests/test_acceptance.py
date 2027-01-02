"""Số lượt chạy, chỗ ùn và camera."""
import numpy as np
import pytest

from evac.analysis import cameras, hotspots
from results.acceptance import MAX_RUNS, MIN_RUNS, MARGIN, assess, conclude, error, factor

from .test_tunnels import simulate, stand  # noqa: F401


def test_factor_matches_published_table():
    # bảng giới hạn dung sai một phía 95%/95%: n = 10, 20, 30
    assert [round(factor(n), 2) for n in (10, 20, 30)] == [2.91, 2.40, 2.22]


@pytest.mark.parametrize("skew", [0.1, 1.0, 1.5])
def test_whole_procedure_rarely_passes_a_bad_option(skew):
    """Mức 95% thật nằm đúng ở mốc, tức phương án chưa đạt. Xét lại sau từng lượt từ lượt 10 tới lượt 65:
    không quá khoảng 5% số lần được cho đạt nhầm."""
    rng = np.random.default_rng(1)
    shape, n = 4 / skew ** 2, np.arange(1, MAX_RUNS + 1)
    x = rng.gamma(shape, 1, (6000, MAX_RUNS))
    limit = np.quantile(rng.gamma(shape, 1, 1000000), 0.95)
    mean, top = x.cumsum(1) / n, np.maximum.accumulate(x, 1)
    spread = np.sqrt(np.maximum((x ** 2).cumsum(1) / n - mean ** 2, 0) * n / np.maximum(n - 1, 1))
    k = np.array([MARGIN * factor(i) if i >= MIN_RUNS else 0 for i in n])
    bound = np.where(n >= MAX_RUNS, top, np.maximum(top, mean + k * spread))
    bound[:, :MIN_RUNS - 1] = np.inf  # chưa đủ 10 lượt thì chưa được kết luận đạt
    assert ((bound <= limit) & (top <= limit)).any(axis=1).mean() < 0.055


def test_more_runs_only_when_needed():
    calm, noisy = [150 + i % 3 for i in range(10)], [130, 170] * 5
    assert assess(calm, 480)["runs_needed"] == MIN_RUNS
    fit = assess(noisy, 480)
    assert 20 < fit["runs_needed"] < MAX_RUNS and error(fit["runs_needed"], fit["spread"]) <= 0.05 * fit["mean"]
    near = [440, 470, 475, 478] * 3  # sát mốc: chỉ 65 lượt đều trong mốc mới kết luận được
    assert assess(near, 480)["runs_needed"] == MAX_RUNS and assess(near, 480)["bound"] > 480
    assert assess((near * 6)[:MAX_RUNS], 480)["bound"] == 478 and assess((near * 6)[:MAX_RUNS], 480)["precise"]
    assert 1 - 0.95 ** MAX_RUNS > 0.95
    assert assess([1, 2], 480) is None


def test_one_conclusion():
    fine = [150 + i % 3 for i in range(10)]
    spot = {"dead": True, "label": "Chân lối bậc 1"}
    assert conclude(fine, 10, 0, 480)["state"] == "ok"
    noted = conclude(fine, 10, 0, 480, hotspots=[spot], pairs={"count": 5, "apart": 1})
    assert noted["state"] == "noted" and len(noted["notes"]) == 2
    wait = conclude(fine, 10, 0, 480, chairs={"places": 16, "waiting": 6})
    assert wait["state"] == "noted" and "6 trong 16 xe lăn" in wait["notes"][0]
    assert conclude(fine[:9], 9, 0, 480)["state"] == "few"
    assert conclude(fine, 10, 0, 151)["state"] == "over"
    assert conclude([500], 10, 0, 480)["state"] == "over"  # 9 lượt kia đã hủy: vẫn đủ để nói không đạt
    assert conclude([440, 470, 475, 478] * 3, 12, 0, 480)["state"] == "unsure"
    assert conclude(fine, 11, 1, 480)["state"] == "stuck"
    assert conclude([], 10, 0, 480)["state"] == "failed" and conclude([], 10, 0, 480, active=True)["state"] == "running"


def test_hotspot_is_where_people_stand(stand):  # noqa: F811
    # 6 người đứng ở chân lối bậc 2 trong 100 giây, tan ra 3 giây rồi đứng tiếp; 6 người đứng 20 giây ở hầm 1
    foot = [(f, 9 + i * 0.05, 1.0) for f in range(1000) if not 500 <= f < 530 for i in range(6)]
    tunnel = [(f, 3.0, -1.0) for f in range(200) for _ in range(6)]
    frame, x, y = zip(*foot, *tunnel)
    found = hotspots.find(stand, frame, x, y, [1] * len(x), 10, [(9.0, 1.0)])
    by = {h["place"]: h for h in found}
    assert found[0]["place"] == "chan-2" and found[0]["lasting"] == 100 and found[0]["stuck"] == 1
    assert by["ham-1"]["queue"] == 6 and by["loi-2"]["lasting"] == 100 and by["loi-3"]["queue"] == 0
    calm = hotspots.find(stand, frame, x, y, [1] * len(x), 10, crossed={"2": list(range(0, 100, 2))})
    merged = hotspots.combine([calm] * 10)
    assert [h["label"] for h in merged if h["dead"]] == ["Lối bậc 2"] and merged[0]["flow"] == pytest.approx(0.5)
    assert not any(h["dead"] for h in hotspots.combine([calm] + [[]] * 9))  # một lượt xui thì chưa gọi là chỗ ùn
    assert hotspots.combine([found] + [[]] * 9)[0]["dead"]  # nhưng có người kẹt thì một lượt cũng tính
    assert not any(h["wait"] for h in hotspots.find(stand, [], [], [], [], 10))


def test_every_exit_has_a_counter_and_seats_are_seen(stand):  # noqa: F811
    plan = cameras.place(stand)
    assert [c["door"] for c in plan["cameras"] if c["kind"] == "count"] == ["1", "2", "3"]
    assert plan["covered"] >= 0.99 and plan["view"] <= 4 and plan["count"] == 3


def test_simulated_cameras_count_everyone(stand, tmp_path):  # noqa: F811
    result, detail = simulate(stand, tmp_path, ["1", "3"])
    seen = detail["cameras"]
    assert result.remaining == 0 and {d: v[-1] for d, v in seen["real"].items()} == {"1": 45, "2": 0, "3": 45}
    assert seen["counted"] <= seen["total"] == 90 and seen["gap"] == pytest.approx((seen["counted"] - 90) / 90)
    assert detail["hotspots"] and {"place", "lasting", "queue"} <= set(detail["hotspots"][0])


def test_half_second_rounds_up_like_the_web():
    found = [c["found"] for c in conclude([400.0] * 9 + [478.5], 10, 0, 480)["checks"]]
    assert "lâu nhất 479 giây" in found

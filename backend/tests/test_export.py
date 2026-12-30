"""File CSV phai du de tinh lai ket luan ma khong can database."""
import csv
import io

from results.export import runs_csv
from results.summary import verdict


def option(times, stuck=0):
    runs = [{"seed": n, "engine_version": "loi", "status": "done", "remaining": 0, "summary": {"total_time": t, "remaining": stuck if n == 1 else 0, "areas": {
        "VIP": {"people": 3, "total_time": t - 9, "remaining": 0, "limit": 360}, "Thường": {"people": 7, "total_time": t, "remaining": 0}}}}
        for n, t in enumerate(times, 1)]
    return {"context": "=1+1", "request": {"mode": "nearest"}, "input_hash": "ab", "people": 10, "runs": runs[::-1]}


def read(data):
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))


def test_verdict_can_be_rebuilt():
    for times, stuck, state in (([400.25] * 10, 0, "ok"), ([400] * 9 + [481], 0, "over"), ([400] * 10, 2, "stuck"), ([400] * 9, 0, "few")):
        rows = [r for r in read(runs_csv(option(times, stuck), 480)) if r["area"] == "all"]
        runs = [{"status": "done", "summary": {"total_time": float(r["total_time_seconds"]), "remaining": int(r["remaining"])}} for r in rows]
        left = sum(int(r["remaining"]) > 0 for r in rows)
        assert verdict(runs, {"stuck": left}, float(rows[0]["limit_seconds"]))["state"] == state
        assert [int(r["seed"]) for r in rows] == sorted(int(r["seed"]) for r in rows) and rows[0]["engine_version"] == "loi"


def test_areas_failed_runs_and_formula():
    o = option([400, 410])
    o["runs"].append({"seed": 3, "engine_version": "loi", "status": "failed", "remaining": 10, "summary": None})
    rows = read(runs_csv(o, 480))
    assert len(rows) == 7 and rows[0]["scenario"] == "'=1+1"
    assert [(r["area"], r["limit_seconds"]) for r in rows[:3]] == [("all", "480"), ("VIP", "360"), ("Thường", "480")]
    assert rows[-1]["status"] == "failed" and rows[-1]["total_time_seconds"] == ""

"""Phan tich quy dao bang PedPy va tao mot trang HTML tu chua de xem."""
import json
import math
from pathlib import Path

import pedpy
from shapely import box

from .stand import Stand

STUCK = 0.2  # m/s, cham hon muc nay coi nhu dang dung cho


def analyse(stand: Stand, db: Path, open_exits: list[str]) -> dict:
    traj = pedpy.load_trajectory_from_jupedsim_sqlite(trajectory_file=db)
    fps = traj.frame_rate
    speed = pedpy.compute_individual_speed(
        traj_data=traj,
        frame_step=int(fps / 2),
        speed_calculation=pedpy.SpeedCalculation.BORDER_SINGLE_SIDED,
    )
    data = traj.data.merge(speed, on=["id", "frame"])
    data["stuck"] = (data.speed < STUCK).astype(int)
    reaction = {int(k): v for k, v in json.loads(db.with_suffix(".json").read_text()).items()}
    # 2 = con ngoi, chua phan ung; khong tinh vao thoi gian dung cho
    data.loc[data.frame / fps < data.id.map(reaction), "stuck"] = 2

    # mat do 2 m x 2 m ngay truoc tung cua dang mo
    peak, peak_door = 0.0, ""
    for name in open_exits:
        x = stand.exits[name].centroid.x
        area = pedpy.MeasurementArea(box(x - 1, -stand.depth, x + 1, -stand.depth + 2))
        density = pedpy.compute_classic_density(traj_data=traj, measurement_area=area).density
        smooth = density.rolling(int(fps), min_periods=1).mean()  # trung binh 1 giay
        if smooth.max() > peak:
            peak, peak_door = float(smooth.max()), name

    # moi nguoi ra cua nao: cua gan vi tri cuoi cung nhat
    last_x = traj.data.sort_values("frame").groupby("id").x.last()
    used = {n: 0 for n in open_exits}
    for x in last_x:
        used[min(open_exits, key=lambda n: abs(stand.exits[n].centroid.x - x))] += 1

    frames = [[] for _ in range(int(data.frame.max()) + 1)]
    for f, x, y, s in zip(data.frame, data.x, data.y, data.stuck):
        frames[int(f)].append([round(x, 2), round(y, 2), int(s)])
    left_at = sorted(traj.data.groupby("id").frame.max() / fps)
    return {
        "fps": fps,
        "frames": frames,
        "people": len(left_at),
        "half": left_at[len(left_at) // 2 - 1],
        "t95": left_at[math.ceil(len(left_at) * 0.95) - 1],
        "wait": float((data.stuck == 1).sum() / fps / len(left_at)),
        "peak": peak,
        "peak_door": peak_door,
        "used": used,
        "open": open_exits,
    }


def ring(poly):
    return [[round(x, 3), round(y, 3)] for x, y in poly.exterior.coords]


def write_page(stand: Stand, scenarios: dict[str, dict], seeds: list[int], out: Path) -> Path:
    results = json.loads((out / "results.json").read_text())
    runs = {}
    for key, scenario in scenarios.items():
        group = [results[key][str(s)] for s in seeds]
        if any(r["remaining"] for r in group):
            raise RuntimeError(f"Phuong an {key} chua thoat het, khong the so sanh")
        each = [analyse(stand, out / f"{key}-{s}.sqlite", scenario["open_exits"]) for s in seeds]
        runs[key] = each[0]  # chieu luot dau, cac so trong bang la trung binh moi luot
        runs[key]["total"] = group[0]["total_time"]
        runs[key]["totals"] = [r["total_time"] for r in group]
        runs[key]["switched"] = sum(r["switched"] for r in group) / len(group)
        for field in ("half", "wait", "peak"):
            runs[key][field] = sum(r[field] for r in each) / len(each)
    payload = {
        "outline": ring(stand.walkable),
        "holes": [[[x, y] for x, y in h.coords] for h in stand.walkable.interiors],
        "aisles": [ring(a) for a in stand.aisles],
        "exits": {k: ring(v) for k, v in stand.exits.items()},
        "bounds": stand.walkable.bounds,
        "runs": runs,
    }
    template = (Path(__file__).parent / "viewer.html").read_text(encoding="utf-8")
    page = out / "xem-thu.html"
    page.write_text(template.replace("__DATA__", json.dumps(payload)), encoding="utf-8")
    return page

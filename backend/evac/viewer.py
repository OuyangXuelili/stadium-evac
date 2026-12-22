"""Phan tich quy dao bang PedPy va tao mot trang HTML tu chua de xem."""
import json
import math
from pathlib import Path

import pedpy
from shapely import box

from .stand import Stand

STUCK = 0.2  # m/s, cham hon muc nay coi nhu dang dung cho
APART = 5.0  # met, gia dinh: xa hon muc nay coi nhu lac nguoi di cung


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
    notes = json.loads(db.with_suffix(".json").read_text())
    reaction = {int(k): v for k, v in notes["reaction"].items()}
    # 2 = con ngoi, chua phan ung; khong tinh vao thoi gian dung cho
    data.loc[data.frame / fps < data.id.map(reaction), "stuck"] = 2

    # mat do 2 m cuoi ngay truoc cho nghen: chan loi bac neu co ham rieng, khong thi truoc cua
    peak, peak_door = 0.0, ""
    for name in open_exits:
        x = stand.exits[name].centroid.x
        spot = box(x - 1, -stand.depth, x + 1, -stand.depth + 2)
        if stand.tunnels:
            left, _, right, _ = stand.aisles[int(name) - 1].bounds
            spot = box(left, 0, right, 2)
        area = pedpy.MeasurementArea(spot)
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
    last = traj.data.groupby("id").frame.max() / fps
    left_at = sorted(last)
    return {
        "groups": _by_group(last, notes),
        "pairs": _pairs(traj.data, notes["pairs"], fps),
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


def _by_group(last, notes) -> dict:
    """Moi nhom: bao nhieu nguoi, con ket bao nhieu, nguoi cuoi va 95% da ra luc nao."""
    stuck, members = set(notes["stuck"]), {}
    for a, group in notes["group"].items():
        members.setdefault(group, []).append(int(a))
    result = {}
    for group, ids in members.items():
        times = sorted(float(last[a]) for a in ids if a not in stuck)
        result[group] = {"people": len(ids), "remaining": len(ids) - len(times),
                         "total_time": times[-1] if times else None,
                         "t95": times[math.ceil(len(times) * 0.95) - 1] if times else None}
    return result


def _pairs(data, pairs, fps) -> dict | None:
    if not pairs:
        return None
    tracks = {i: t.set_index("frame")[["x", "y"]] for i, t in data[data.id.isin([a for p in pairs for a in p])].groupby("id")}
    gaps = []
    for a, b in pairs:
        apart = (tracks[a] - tracks[b]).dropna()
        gaps.append(float((apart.x ** 2 + apart.y ** 2).max() ** 0.5))
    return {"count": len(gaps), "max_gap": max(gaps), "apart": sum(g > APART for g in gaps)}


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

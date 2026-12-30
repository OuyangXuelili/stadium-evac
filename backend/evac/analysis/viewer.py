"""Phân tích quỹ đạo bằng PedPy và tạo một trang HTML tự chứa để xem.

Nhận: file quỹ đạo. Trả: số liệu của lượt và từng khung hình."""
import json
import math
from pathlib import Path
from statistics import fmean, median

import pedpy
from shapely import box

from . import cameras, hotspots
from ..audience import GROUPS
from ..layout.stand import Stand

STUCK = 0.2  # m/s, chậm hơn mức này coi như đang đứng chờ
APART = 5.0  # mét, giả định: xa hơn mức này coi như lạc người đi cùng


def moving(db: Path):
    """(quỹ đạo, từng người ở từng khung hình kèm cột stuck: 0 đang đi, 1 đứng chờ, 2 còn ngồi, ghi chú của lượt, số khung mỗi giây)."""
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
    # 2 = còn ngồi, chưa phản ứng; không tính vào thời gian đứng chờ
    data.loc[data.frame / fps < data.id.map(reaction), "stuck"] = 2
    return traj, data, notes, fps


def analyse(stand: Stand, db: Path, open_exits: list[str]) -> dict:
    traj, data, notes, fps = moving(db)

    # mật độ 2 m cuối ngay trước chỗ nghẽn: chân lối bậc nếu có hầm riêng, không thì trước cửa
    peak, peak_door = 0.0, ""
    for name in open_exits:
        x = stand.exits[name].centroid.x
        spot = box(x - 1, -stand.depth, x + 1, -stand.depth + 2)
        if stand.tunnels:
            left, _, right, _ = stand.aisles[int(name) - 1].bounds
            spot = box(left, 0, right, 2)
        if stand.wells:
            w = stand.wells[int(name) - 1]
            spot = box(w.x - w.width / 2, w.mouth, w.x + w.width / 2, w.wall)
        area = pedpy.MeasurementArea(spot)
        density = pedpy.compute_classic_density(traj_data=traj, measurement_area=area).density
        smooth = density.rolling(int(fps), min_periods=1).mean()  # trung bình 1 giây
        if smooth.max() > peak:
            peak, peak_door = float(smooth.max()), name

    # mỗi người ra cửa nào: cửa gần vị trí cuối cùng nhất. Xe lăn đi lối phẳng riêng, đếm ở nhóm wheelchair
    walk = traj.data[~traj.data.id.isin([int(a) for a, g in notes["group"].items() if g == "wheelchair"])]
    last_x = walk.sort_values("frame").groupby("id").x.last()
    used = {n: 0 for n in open_exits}
    for x in last_x:
        used[min(open_exits, key=lambda n: abs(stand.exits[n].centroid.x - x))] += 1

    frames = [[] for _ in range(int(data.frame.max()) + 1)]
    group = {int(a): GROUPS.index(g) for a, g in notes["group"].items()}  # số thứ tự nhóm, để web tô riêng từng nhóm
    for a, f, x, y, s in zip(data.id, data.frame, data.x, data.y, data.stuck):
        frames[int(f)].append([round(x, 2), round(y, 2), int(s), *([group[a]] if group else [])])
    last = traj.data.groupby("id").frame.max() / fps
    left_at = sorted(last)
    d = data[data.stuck == 1]
    ends = traj.data.sort_values("frame").groupby("id").last()
    stuck_at = [(float(ends.x[a]), float(ends.y[a])) for a in notes["stuck"] if a not in notes.get("hit", []) + notes.get("down", [])]
    when, door_of = cameras.crossings(stand, traj.data.frame, traj.data.id, traj.data.x, traj.data.y, fps)
    crossed = {}
    for a, t in when.items():
        crossed.setdefault(door_of[a], []).append(t)
    held = set(notes["stuck"])
    incident = notes.get("incident")
    if incident:  # người cuối cùng thật sự ra được, không tính người bị trúng hoặc bị cô lập
        incident["last_out"] = max((float(t) for a, t in last.items() if a not in held), default=0.0)
    return {
        "incident": incident,
        "hotspots": hotspots.find(stand, d.frame, d.x, d.y, d.stuck, fps, stuck_at, crossed),
        "cameras": cameras.readings(stand, when, door_of, seed=len(when)),
        "groups": _by_group(last, notes, gaps := _gaps(traj.data, notes["pairs"])),
        "pairs": {"count": len(gaps), "max_gap": max(gaps.values()), "apart": sum(g > APART for g in gaps.values())} if gaps else None,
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


def _by_group(last, notes, gaps) -> dict:
    """Mỗi nhóm: bao nhiêu người, còn kẹt bao nhiêu, người cuối và 95% đã ra lúc nào, và cách họ đi: tốc độ trên đường phẳng,
    lúc đứng dậy, bao nhiêu người đổi lối, bao nhiêu người có lúc cách người đi cùng quá APART mét."""
    stuck, members = set(notes["stuck"]), {}
    switched, apart = set(notes["switched"]), {a for pair, g in gaps.items() if g > APART for a in pair}
    paired = {a for pair in gaps for a in pair}
    for a, group in notes["group"].items():
        members.setdefault(group, []).append(int(a))
    result = {}
    for group, ids in members.items():
        times = sorted(float(last[a]) for a in ids if a not in stuck)
        result[group] = {"people": len(ids), "remaining": len(ids) - len(times),
                         "total_time": times[-1] if times else None,
                         "t95": times[math.ceil(len(times) * 0.95) - 1] if times else None,
                         "speed": fmean(notes["speed"][str(a)] for a in ids), "start": median(notes["reaction"][str(a)] for a in ids),
                         "switched": len(switched.intersection(ids)), "paired": len(paired.intersection(ids)), "apart": len(apart.intersection(ids))}
    return result


def _gaps(data, pairs) -> dict[tuple[int, int], float]:
    """Mỗi cặp đi cùng nhau có lúc cách nhau xa nhất bao nhiêu mét."""
    tracks = {i: t.set_index("frame")[["x", "y"]] for i, t in data[data.id.isin([a for p in pairs for a in p])].groupby("id")}
    gaps = {}
    for a, b in pairs:
        apart = (tracks[a] - tracks[b]).dropna()
        gaps[a, b] = float((apart.x ** 2 + apart.y ** 2).max() ** 0.5)
    return gaps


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
        runs[key] = each[0]  # chiếu lượt đầu, các số trong bảng là trung bình mọi lượt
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

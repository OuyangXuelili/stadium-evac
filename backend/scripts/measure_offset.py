"""Đo dữ liệu đặt lên digital twin lệch bao nhiêu so với mặt bằng, từng khu:

    uv run python -m scripts.measure_offset <khu 1 .json> <khu 2 .json> ...

Nhận: file cấu hình của load_stand, có facts.place. Trả: độ lệch lớn nhất, tính bằng mét, của chỗ ghép tầng, chỗ engine đặt người
ở giây 0 và chỗ bản 3D vẽ ghế, người, lối ra. Engine chỉ chạy 1 giây, không ra kết quả sơ tán nào. Cần Node để dựng bản 3D."""
import json
import math
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from pathlib import Path

from evac.audience import by_share
from evac.layout.drawing import stand_from
from evac.layout.from_stand import to_place
from evac.layout.join import Part
from evac.simulate import run
from evac.layout.stand import Stand
from evac.analysis.viewer import analyse
from scripts.load_stand import read_spec
from stands.layout import describe_layout

DRAW = Path(__file__).parents[2] / "frontend" / "scripts" / "positions-3d.mjs"


def worst(expected, found) -> float:
    if len(expected) != len(found):
        raise ValueError(f"Mặt bằng có {len(expected)} điểm nhưng đo được {len(found)}")
    return max(math.dist(a, b) for a, b in zip(expected, found))


def draw(areas: list[dict]) -> list[dict]:
    done = subprocess.run(["node", str(DRAW)], input=json.dumps(areas).encode(), capture_output=True, timeout=120)
    if done.returncode:
        raise RuntimeError(done.stderr.decode("utf-8", "replace")[-800:])
    return json.loads(done.stdout)


def start(stand: Stand, folder: Path) -> tuple[list, list]:
    """Chỗ từng người ở giây 0: bản engine ghi, và bản đã làm tròn gửi lên web."""
    out, opened = folder / "giay-0.sqlite", list(stand.exits)
    run(stand, opened, out, audience=by_share(stand), limit=1)
    with closing(sqlite3.connect(out)) as db:
        first = db.execute("select pos_x, pos_y from trajectory_data where frame = 0 order by id").fetchall()
    return first, analyse(stand, out, opened)["frames"][0]


def measure(areas: list[tuple[str, Stand, dict, float]]) -> list[dict]:
    """areas: (mã khu, mặt bằng, chỗ đặt trên mặt bằng chung, độ dốc)."""
    rows, asked = [], []
    for code, stand, at, slope in areas:
        s = -1 if at["turn"] else 1
        common = lambda p, s=s, at=at: (at["x"] + s * p[0], at["y"] + s * p[1])  # noqa: E731
        opened = list(stand.exits)
        whole = to_place(stand, opened, by_share(stand))
        joined = Part(code, whole, at["x"], at["y"], at["turn"]).moved(0)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            first, shown = start(stand, Path(folder))
        seats = [common(p) for p in stand.seats]
        door = {k: common(((r.bounds[0] + r.bounds[2]) / 2, r.bounds[1])) for k, r in stand.exits.items()}
        rows.append({"code": code, "seats": len(seats), "exits": len(door), "expected": seats, "door": door,
                     "join": max(worst(seats, [p.cho for p in joined.nguoi]),
                                 *(math.dist(common(stand.exits[k].centroid.coords[0]), [sum(c) / 2 for c in ((min(x), max(x)) for x in zip(*joined.dich[f"{code}-{k}"].vung))]) for k in door)),
                     "engine": worst(stand.seats, first)})
        asked.append({"layout": describe_layout(stand, opened), "slope": slope, "place": at, "people": shown})
    for row, got in zip(rows, draw(asked)):
        seats, door = row.pop("expected"), row.pop("door")
        row |= {"seats_3d": worst(seats, got["seats"]), "people_3d": worst(seats, got["people"]),
                "exits_3d": worst([door[k] for k in door], [got["exits"][k] for k in door])}
    return rows


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    sys.stdout.reconfigure(encoding="utf-8")
    found = []
    for path in map(Path, sys.argv[1:]):
        config = json.loads(path.read_text(encoding="utf-8"))
        at = config["facts"]["place"]
        found.append((at["code"], stand_from(read_spec(path.parent / config["drawing"])), at, config["facts"].get("slope") or 0.0))
    print("Khu | Ghế | Lối ra | Ghép tầng | Engine giây 0 | Ghế 3D | Người 3D | Lối ra 3D   (lệch lớn nhất, mét)")
    for r in measure(found):
        print(r["code"], r["seats"], r["exits"], *(f"{r[k]:.4f}" for k in ("join", "engine", "seats_3d", "people_3d", "exits_3d")), sep=" | ")

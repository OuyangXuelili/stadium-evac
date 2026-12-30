"""Hình vẽ một mặt bằng để hiện trên web: ghế, lối ra, khu, phiếu phân luồng đề xuất và chỗ đặt camera. Chưa mô phỏng.

Nhận: mặt bằng và các lối đang mở. Trả: tọa độ và danh sách để web vẽ."""
import json
from dataclasses import asdict
from functools import lru_cache

from evac.analysis import cameras
from evac.layout.stand import Stand
from evac.analysis.viewer import ring
from evac.layout.zones import exit_choices, nearest_plan, suggest_plan, zone_sizes

from .spec import Situation, stand_of


@lru_cache(8)
def _cameras(text: str) -> dict:
    return cameras.place(stand_of(json.loads(text)))


def cameras_of(spec: dict) -> dict:
    """Danh sách camera cho mặt bằng này. Giữ lại kết quả vì chỉ phụ thuộc mặt bằng."""
    return _cameras(json.dumps(spec, sort_keys=True))


def layout(body: Situation) -> dict:
    return describe_layout(body.spec.build(), body.open_doors())


def describe_layout(stand: Stand, opened: list[str], seats: list[int] | None = None) -> dict:
    """Mặt bằng, các khu và phiếu phân luồng đề xuất (chưa mô phỏng).

    seats: ghế có người. Mặt bằng luôn trả đủ ghế, vì khán đài vắng thì ghế vẫn ở đó; taken là vị trí những ghế có người."""
    here = None if seats is None else [stand.seats[i] for i in seats]
    return {
        "outline": ring(stand.walkable),
        "holes": [[[x, y] for x, y in h.coords] for h in stand.walkable.interiors],
        "aisles": [ring(a) for a in stand.aisles],
        "exits": {k: ring(v) for k, v in stand.exits.items()},
        "bounds": stand.walkable.bounds,
        "seats": stand.seats,
        "taken": here,
        "tunnels": stand.tunnels,
        "wells": [asdict(w) for w in stand.wells],
        "bays": list(stand.bays),
        "zones": zone_sizes(stand, here),
        "usual": nearest_plan(stand, opened),
        "choices": exit_choices(stand, opened),
        "suggested": suggest_plan(stand, opened, here),
    }

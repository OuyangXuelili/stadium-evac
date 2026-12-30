"""Đọc bản vẽ DXF một khán đài thẳng, một tầng, thành mặt bằng mô phỏng.

Người dùng chỉ ra layer nào là hành lang, lối đi, ghế, cửa. Kết quả được đưa về mét, gốc
tọa độ ở chân khán đài: ghế nằm trên (y > 0), hành lang và cửa nằm dưới (y < 0).
Phần đi lại trong hàng ghế không có trong bản vẽ, nên được suy ra từ vị trí ghế.

Nhận: file DXF, layer nào là gì. Trả: Stand."""
import io
import math
import unicodedata

import ezdxf
from ezdxf import recover
from shapely import LineString, MultiPoint, Point, Polygon, STRtree, affinity, box, polygonize, prepare, unary_union

from . import stairwell
from .stand import Stand, StandSpec, build_stand
from .wheelchair import with_bays

ROLES = {"concourse": "hành lang", "aisles": "lối đi", "seats": "ghế", "doors": "cửa", "obstacles": "vật cản"}
WORDS = {
    "concourse": ("hanh_lang", "hanhlang", "concourse", "corridor"),
    "aisles": ("loi_di", "loidi", "cau_thang", "cauthang", "aisle", "stair"),
    "seats": ("ghe", "seat", "chair"),
    "doors": ("cua", "door", "exit", "gate"),
    "obstacles": ("vat_can", "vatcan", "cot", "column", "obstacle"),
}
UNITS = {"mm": 0.001, "cm": 0.01, "m": 1.0, "inch": 0.0254, "ft": 0.3048}
INSUNITS = {1: "inch", 2: "ft", 4: "mm", 5: "cm", 6: "m"}
ROW_CLEAR = StandSpec.row_clear
SEAT_SIDE = 0.35  # từ tâm ghế ngoài cùng tới mép hàng
GAP = 0.3  # sai số cho phép khi các phần không vẽ chạm khít nhau
MAX_SEATS = 5000


class DrawingError(ValueError):
    """Bản vẽ không dùng được; nội dung viết cho người dùng đọc."""


def _lines(entity) -> list[LineString]:
    kind = entity.dxftype()
    if kind == "INSERT":
        return [line for e in entity.virtual_entities() for line in _lines(e)]
    if kind == "LINE":
        points = [entity.dxf.start, entity.dxf.end]
    elif kind in ("LWPOLYLINE", "POLYLINE", "CIRCLE", "ARC", "ELLIPSE", "SPLINE"):
        points = list(ezdxf.path.make_path(entity).flattening(distance=10 if kind == "CIRCLE" else 1))
    else:
        return []
    points = [(p.x, p.y) for p in points]
    return [LineString(points)] if len(set(points)) > 1 else []


def read(data: bytes) -> tuple[dict, str | None]:
    """Trả về {layer: [đối tượng]} và đơn vị ghi trong file (None nếu không ghi)."""
    if data[:4] == b"AC10":
        raise DrawingError("Đây là file DWG. Hãy lưu lại thành DXF trong phần mềm CAD rồi nhập.")
    try:
        doc, _ = recover.read(io.BytesIO(data))
    except Exception as e:  # ezdxf ném nhiều loại lỗi với file hỏng
        raise DrawingError("Không đọc được file. Hãy kiểm tra đây có phải file DXF không.") from e
    layers: dict = {}
    for entity in doc.modelspace():
        layers.setdefault(entity.dxf.layer, []).append(entity)
    return layers, INSUNITS.get(doc.header.get("$INSUNITS", 0))


def guess(layers) -> dict[str, str | None]:
    """Đoán layer theo tên, người dùng sửa lại được."""
    plain = {}
    for name in layers:
        text = unicodedata.normalize("NFD", name.lower().replace("đ", "d"))
        plain[name] = "".join(c for c in text if not unicodedata.combining(c)).replace(" ", "_").replace("-", "_")
    found, used = {}, set()
    for role, words in WORDS.items():
        found[role] = next((n for n, p in plain.items() if n not in used and any(w in p for w in words)), None)
        used.add(found[role])
    return found


def _seat(entity):
    kind = entity.dxftype()
    if kind == "POINT":
        return entity.dxf.location.x, entity.dxf.location.y
    if kind == "CIRCLE":
        return entity.dxf.center.x, entity.dxf.center.y
    if kind == "INSERT":  # tâm của ký hiệu ghế, vì điểm chèn có thể nằm ở góc
        if lines := _lines(entity):
            x0, y0, x1, y1 = unary_union(lines).bounds
            return (x0 + x1) / 2, (y0 + y1) / 2
        return entity.dxf.insert.x, entity.dxf.insert.y
    if kind in ("LWPOLYLINE", "POLYLINE") and (lines := _lines(entity)):
        x0, y0, x1, y1 = lines[0].bounds
        return (x0 + x1) / 2, (y0 + y1) / 2
    return None


def _areas(entities) -> list[Polygon]:
    lines = [line for e in entities for line in _lines(e)]
    return list(polygonize([unary_union(lines)]).geoms) if lines else []


def convert(layers: dict, mapping: dict[str, str | None], unit: str) -> dict:
    """Chuyển các layer đã chọn thành mô tả mặt bằng (mét)."""
    for role in ("concourse", "aisles", "seats", "doors"):
        if not layers.get(mapping.get(role)):
            raise DrawingError(f"Chưa chọn layer cho {ROLES[role]}")
    picked = {role: layers.get(mapping.get(role)) or [] for role in ROLES}
    floor = unary_union(_areas(picked["concourse"]))
    aisles = _areas(picked["aisles"])
    obstacles = _areas(picked["obstacles"])
    seats = [p for e in picked["seats"] if (p := _seat(e))]
    # cửa có thể là hình chữ nhật hoặc một đoạn thẳng; các nét chạm nhau là cùng một cửa
    door_lines = [line for e in picked["doors"] for line in _lines(e)]
    if floor.is_empty:
        raise DrawingError("Layer hành lang không có đường khép kín")
    if not aisles:
        raise DrawingError("Layer lối đi không có đường khép kín")
    if not seats:
        raise DrawingError("Layer ghế không có điểm, hình tròn, khung hoặc ký hiệu ghế nào")
    if not door_lines:
        raise DrawingError("Layer cửa không có nét nào")
    doors = unary_union([line.buffer(0.01 / UNITS[unit]) for line in door_lines])
    doors = list(getattr(doors, "geoms", [doors]))

    # xoay theo góc vuông để ghế nằm phía trên hành lang
    middle, stand = floor.centroid, MultiPoint(seats).centroid
    dx, dy = stand.x - middle.x, stand.y - middle.y
    turn = 0 if dy >= abs(dx) else 180 if -dy >= abs(dx) else 90 if dx > 0 else -90
    rotated = affinity.rotate(floor, turn, origin=(0, 0))
    x0, _, _, top = rotated.bounds
    scale = UNITS[unit]

    def place(shape):
        shape = affinity.translate(affinity.rotate(shape, turn, origin=(0, 0)), -x0, -top)
        return affinity.scale(shape, scale, scale, origin=(0, 0))

    def ring(shape):
        return [(round(x, 3), round(y, 3)) for x, y in shape.exterior.coords[:-1]]

    floor = place(floor)
    if floor.geom_type != "Polygon":
        raise DrawingError("Hành lang phải là một vùng liền nhau")
    span = floor.bounds[2] - floor.bounds[0]
    if not 2 <= span <= 400:
        raise DrawingError(f"Hành lang dài {span:.4g} m, có thể sai đơn vị. Hãy chọn lại đơn vị của bản vẽ.")
    placed = []
    for a in map(place, aisles):
        left, low, right, high = a.bounds
        if a.area < 0.95 * (right - left) * (high - low):
            raise DrawingError("Lối đi phải là hình chữ nhật vuông góc với hành lang. Khán đài cong chưa hỗ trợ.")
        if abs(low) > GAP:
            raise DrawingError("Chân lối đi phải chạm hành lang")
        placed.append((round(left, 3), round(right, 3), round(high, 3)))
    bottom = floor.bounds[1]
    gates = []
    for d in map(place, doors):
        left, low, right, high = d.bounds
        if low - GAP > bottom or high + GAP < bottom:
            raise DrawingError("Cửa phải nằm trên tường ngoài của hành lang, đối diện khán đài")
        gates.append((round(left + 0.01, 3), round(right - 0.01, 3)))
    return {
        "concourse": ring(floor),
        "obstacles": [ring(o) for o in map(place, obstacles)],
        "aisles": sorted(placed),
        "seats": sorted(((round(p.x, 3), round(p.y, 3)) for p in (place(Point(s)) for s in seats)),
                        key=lambda p: (p[1], p[0])),
        "doors": sorted(gates),
    }


def build_drawing(d: dict) -> Stand:
    """Dựng mặt bằng mô phỏng và kiểm tra mọi ghế đều có đường ra."""
    floor = Polygon(d["concourse"])
    if not floor.is_valid or floor.is_empty:
        raise DrawingError("Đường bao hành lang bị tự cắt")
    x0, bottom, x1, _ = floor.bounds
    depth = -bottom
    if not 1 <= len(d["seats"]) <= MAX_SEATS:
        raise DrawingError(f"Khán đài phải có từ 1 đến {MAX_SEATS} ghế")
    if not d["aisles"] or not d["doors"]:
        raise DrawingError("Cần ít nhất một lối đi và một cửa")
    if depth < 2:
        raise DrawingError(f"Hành lang chỉ sâu {depth:.2f} m, cần ít nhất 2 m")

    blocks = [Polygon(o) for o in d["obstacles"]]
    parts = [floor.difference(unary_union(blocks)) if blocks else floor]
    aisles = []
    for left, right, top in sorted(d["aisles"]):
        if right - left < 0.8:
            raise DrawingError(f"Có lối đi chỉ rộng {right - left:.2f} m, cần ít nhất 0,8 m".replace(".", ","))
        aisles.append(box(left, 0, right, top))
        parts.append(box(left, -0.1 - GAP, right, top))

    points = [Point(p) for p in d["seats"]]
    if len(STRtree(points).query(points, "dwithin", 0.38)[0]) > len(points):  # mỗi ghế luôn tìm thấy chính nó
        raise DrawingError("Có hai ghế trùng hoặc quá sát nhau, cần ít nhất 0,4 m")
    rows: dict[int, list] = {}
    for x, y in d["seats"]:
        i = min(range(len(aisles)), key=lambda i: abs(aisles[i].centroid.x - x))
        left, _, right, top = aisles[i].bounds
        if left <= x <= right:
            raise DrawingError("Có ghế nằm trong lối đi")
        if not 0 < y < top:
            raise DrawingError("Có ghế nằm ngoài chiều dài của lối đi gần nhất")
        rows.setdefault(i, []).append((y, x))
    for i, seats in rows.items():
        left, _, right, _ = aisles[i].bounds
        seats.sort()
        groups = [[seats[0]]]
        for seat in seats[1:]:
            if seat[0] - groups[-1][0][0] > 0.2:
                groups.append([])
            groups[-1].append(seat)
        levels = [sum(y for y, _ in g) / len(g) for g in groups]
        if any(b - a < ROW_CLEAR + 0.05 for a, b in zip(levels, levels[1:])):
            raise DrawingError("Hai hàng ghế cách nhau quá gần, cần ít nhất 0,6 m")
        for level, group in zip(levels, groups):
            xs = sorted(x for _, x in group)
            parts.append(box(min(left, xs[0] - SEAT_SIDE), level - ROW_CLEAR / 2,
                             max(right, xs[-1] + SEAT_SIDE), level + ROW_CLEAR / 2))

    exits = {}
    for n, (left, right) in enumerate(sorted(d["doors"]), 1):
        if right - left < 0.8:
            raise DrawingError(f"Cửa {n} chỉ rộng {right - left:.2f} m, cần ít nhất 0,8 m".replace(".", ","))
        if left < x0 - 0.01 or right > x1 + 0.01:
            raise DrawingError(f"Cửa {n} nằm ngoài hành lang")
        parts.append(box(left, -depth - 1.5, right, -depth + 0.1))
        exits[str(n)] = box(left, -depth - 1.5, right, -depth - 1.0)

    walkable = unary_union(parts)
    if walkable.geom_type != "Polygon":
        raise DrawingError("Có phần khán đài không nối được với hành lang")
    _reachable(walkable, points, exits)
    if any(math.isclose(a[1], b[0], abs_tol=0.3) or b[0] < a[1]
           for a, b in zip(sorted(d["doors"]), sorted(d["doors"])[1:])):
        raise DrawingError("Hai cửa chồng hoặc quá sát nhau")
    return Stand(walkable, aisles, [tuple(s) for s in d["seats"]], exits, x1 - x0, depth,
                 _own_tunnels(floor, aisles, exits, depth))


def _reachable(walkable, points, exits) -> None:
    room = walkable.buffer(-0.16)  # người có bán kính 0,15 m vẫn phải lọt qua
    main = max(getattr(room, "geoms", [room]), key=lambda g: g.area)
    prepare(main)
    reach = main.buffer(0.02)
    prepare(reach)
    if not all(reach.contains(p) for p in points) or not all(
            reach.intersects(e) for e in exits.values()):
        raise DrawingError("Có ghế hoặc cửa bị chặn đường, người không đi qua được")


def _own_tunnels(floor, aisles, exits, depth) -> bool:
    """Ngay dưới khán đài, hành lang tách thành các hầm, mỗi hầm nối một lối bậc với một cửa."""
    cut = floor.intersection(LineString([(floor.bounds[0], y := -min(2.0, depth / 2)), (floor.bounds[2], y)]))
    return 1 < len(aisles) == len(exits) == len(getattr(cut, "geoms", [cut]))


def build_wells(d: dict) -> Stand:
    """Khán đài có cầu thang giữa hàng ghế."""
    wells = stairwell.wells_from(d)
    if error := stairwell.problems(d, wells):
        raise DrawingError(error)
    walkable = stairwell.floor(d, wells)
    if walkable.geom_type != "Polygon":
        raise DrawingError("Có phần khán đài không nối được với cầu thang")
    exits = {str(k): stairwell.goal_of(w) for k, w in enumerate(wells, 1)}
    aisles = [box(w.x - w.aisle / 2, 0, w.x + w.aisle / 2, d["top"]) for w in wells]
    _reachable(walkable, [Point(p) for p in d["seats"]], exits)
    return Stand(walkable, aisles, [tuple(p) for p in d["seats"]], exits, d["width"], 0.0, True, wells,
                 rear={stairwell.rear_name(k, wells): stairwell.rear_goal(w, d) for k, w in enumerate(wells, 1)} if d.get("rear") else {})


def stand_from(spec: dict) -> Stand:
    """Mặt bằng từ bản vẽ, từ mô tả cầu thang giữa hàng ghế hoặc từ các kích thước nhập tay."""
    if "stairs" in spec:
        return build_wells(spec)
    if spec.get("bays"):
        try:
            return with_bays(build_drawing(spec), spec["bays"])
        except ValueError as e:
            raise DrawingError(str(e)) from e
    return build_drawing(spec) if "concourse" in spec else build_stand(StandSpec(**spec))

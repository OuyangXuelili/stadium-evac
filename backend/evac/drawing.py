"""Doc ban ve DXF mot khan dai thang, mot tang, thanh mat bang mo phong.

Nguoi dung chi ra layer nao la hanh lang, loi di, ghe, cua. Ket qua duoc dua ve met, goc
toa do o chan khan dai: ghe nam tren (y > 0), hanh lang va cua nam duoi (y < 0).
Phan di lai trong hang ghe khong co trong ban ve, nen duoc suy ra tu vi tri ghe.
"""
import io
import math
import unicodedata

import ezdxf
from ezdxf import recover
from shapely import LineString, MultiPoint, Point, Polygon, STRtree, affinity, box, polygonize, prepare, unary_union

from .stand import Stand, StandSpec, build_stand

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
SEAT_SIDE = 0.35  # tu tam ghe ngoai cung toi mep hang
GAP = 0.3  # sai so cho phep khi cac phan khong ve cham khit nhau
MAX_SEATS = 5000


class DrawingError(ValueError):
    """Ban ve khong dung duoc; noi dung viet cho nguoi dung doc."""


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
    """Tra ve {layer: [doi tuong]} va don vi ghi trong file (None neu khong ghi)."""
    if data[:4] == b"AC10":
        raise DrawingError("Đây là file DWG. Hãy lưu lại thành DXF trong phần mềm CAD rồi nhập.")
    try:
        doc, _ = recover.read(io.BytesIO(data))
    except Exception as e:  # ezdxf nem nhieu loai loi voi file hong
        raise DrawingError("Không đọc được file. Hãy kiểm tra đây có phải file DXF không.") from e
    layers: dict = {}
    for entity in doc.modelspace():
        layers.setdefault(entity.dxf.layer, []).append(entity)
    return layers, INSUNITS.get(doc.header.get("$INSUNITS", 0))


def guess(layers) -> dict[str, str | None]:
    """Doan layer theo ten, nguoi dung sua lai duoc."""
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
    if kind == "INSERT":  # tam cua ky hieu ghe, vi diem chen co the nam o goc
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
    """Chuyen cac layer da chon thanh mo ta mat bang (met)."""
    for role in ("concourse", "aisles", "seats", "doors"):
        if not layers.get(mapping.get(role)):
            raise DrawingError(f"Chưa chọn layer cho {ROLES[role]}")
    picked = {role: layers.get(mapping.get(role)) or [] for role in ROLES}
    floor = unary_union(_areas(picked["concourse"]))
    aisles = _areas(picked["aisles"])
    obstacles = _areas(picked["obstacles"])
    seats = [p for e in picked["seats"] if (p := _seat(e))]
    # cua co the la hinh chu nhat hoac mot doan thang; cac net cham nhau la cung mot cua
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

    # xoay theo goc vuong de ghe nam phia tren hanh lang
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
    """Dung mat bang mo phong va kiem tra moi ghe deu co duong ra."""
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
    if len(STRtree(points).query(points, "dwithin", 0.38)[0]) > len(points):  # moi ghe luon tim thay chinh no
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
    room = walkable.buffer(-0.16)  # nguoi co ban kinh 0,15 m van phai lot qua
    main = max(getattr(room, "geoms", [room]), key=lambda g: g.area)
    prepare(main)
    reach = main.buffer(0.02)
    prepare(reach)
    if not all(reach.contains(p) for p in points) or not all(
            reach.intersects(e) for e in exits.values()):
        raise DrawingError("Có ghế hoặc cửa bị chặn đường, người không đi qua được")
    if any(math.isclose(a[1], b[0], abs_tol=0.3) or b[0] < a[1]
           for a, b in zip(sorted(d["doors"]), sorted(d["doors"])[1:])):
        raise DrawingError("Hai cửa chồng hoặc quá sát nhau")
    return Stand(walkable, aisles, [tuple(s) for s in d["seats"]], exits, x1 - x0, depth,
                 _own_tunnels(floor, aisles, exits, depth))


def _own_tunnels(floor, aisles, exits, depth) -> bool:
    """Ngay duoi khan dai, hanh lang tach thanh cac ham, moi ham noi mot loi bac voi mot cua."""
    cut = floor.intersection(LineString([(floor.bounds[0], y := -min(2.0, depth / 2)), (floor.bounds[2], y)]))
    return 1 < len(aisles) == len(exits) == len(getattr(cut, "geoms", [cut]))


def stand_from(spec: dict) -> Stand:
    """Mat bang tu ban ve hoac tu cac kich thuoc nhap tay."""
    return build_drawing(spec) if "concourse" in spec else build_stand(StandSpec(**spec))

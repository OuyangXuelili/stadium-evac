"""Ghép nhiều khu của cùng một tầng thành một nơi để mô phỏng chung.

Mỗi khu có mặt bằng riêng và chỗ đặt trên hệ tọa độ chung: gốc (x, y), quay 0 hoặc 180 độ. Tên điểm, đoạn, lối ra
và khối ghế được thêm mã khu ở trước, ví dụ lối "1" của khu A thành "A-1". Người ở khu nào vẫn đi đường của khu đó.

Nhận: Place của từng khu, vị trí trên mặt bằng chung. Trả: một Place cho cả tầng."""
from dataclasses import dataclass, replace

from shapely import box, unary_union

from .place import Place, PlaceError, check, ring

SEAM = 0.02  # mét: hai khu đo riêng từ cùng bản vẽ có thể hở vài mm ở ranh giới


@dataclass(frozen=True)
class Part:
    code: str
    place: Place
    x: float = 0.0
    y: float = 0.0
    turn: int = 0

    def at(self, p) -> tuple[float, float]:
        s = -1 if self.turn else 1
        return round(self.x + s * p[0], 3), round(self.y + s * p[1], 3)

    def moved(self, first: int) -> Place:
        """Khu này trong hệ tọa độ chung. first: số người của các khu xếp trước."""
        name, line = lambda n: f"{self.code}-{n}", lambda ps: [self.at(p) for p in ps]
        p = self.place
        return replace(
            p, vung={"ngoai": line(p.vung["ngoai"]), "lo": [line(h) for h in p.vung["lo"]]},
            diem={name(k): replace(v, toa_do=self.at(v.toa_do)) for k, v in p.diem.items()},
            doan={name(k): replace(v, tu=name(v.tu), den=name(v.den), vung=v.vung and line(v.vung)) for k, v in p.doan.items()},
            dich={name(k): replace(v, diem=name(v.diem), vung=line(v.vung)) for k, v in p.dich.items()},
            nguoi=[replace(q, cho=self.at(q.cho), vao=self.at(q.vao), khu=name(q.khu), duong=[name(d) for d in q.duong], dich=name(q.dich),
                           di_cung=None if q.di_cung is None else q.di_cung + first) for q in p.nguoi],
            chan=[name(c) for c in p.chan])


def join(parts: list[Part], links: list[tuple[float, float, float, float]] = (), name: str = "Cả tầng") -> Place:
    """links: các đoạn sàn nối giữa hai khu, (trái, dưới, phải, trên) trong hệ tọa độ chung."""
    if len({p.code for p in parts}) < len(parts):
        raise PlaceError("Hai khu trùng mã")
    if any(p.turn not in (0, 180) for p in parts):
        raise PlaceError("Chỉ ghép được khu quay 0 hoặc 180 độ")
    if any(p.place.thong_so != parts[0].place.thong_so for p in parts):
        raise PlaceError("Các khu dùng thông số khác nhau")
    moved, first = [], 0
    for p in parts:
        moved.append(p.moved(first))
        first += len(p.place.nguoi)
    areas = [m.area for m in moved]
    for i, a in enumerate(areas):
        for j in range(i):
            if a.intersection(areas[j]).area > 0.1:
                raise PlaceError(f"Khu {parts[j].code} và khu {parts[i].code} chồng lên nhau")
    floor = unary_union([*areas, *(box(*b) for b in links)]).buffer(SEAM, join_style="mitre").buffer(-SEAM, join_style="mitre")
    if floor.geom_type != "Polygon":
        raise PlaceError("Các khu chưa liền nhau, cần thêm đoạn sàn nối")
    whole = replace(
        parts[0].place, ten=name, vung=ring(floor), nguoi=[q for m in moved for q in m.nguoi], chan=[c for m in moved for c in m.chan],
        diem={k: v for m in moved for k, v in m.diem.items()}, doan={k: v for m in moved for k, v in m.doan.items()},
        dich={k: v for m in moved for k, v in m.dich.items()}, gia_lap=any(m.gia_lap for m in moved),
        moc=None, ve={"moc_tung_khu": {p.code: p.place.moc for p in parts}, "noi": [list(b) for b in links],
                      "du_phong": [f"{p.code}-{d}" for p in parts for d in p.place.ve.get("du_phong", [])],
                      "hang": sorted({q.cho[1] for m in moved for q in m.nguoi}),
                      "dat": {p.code: [p.x, p.y, p.turn] for p in parts}, "san": {p.code: m.vung for p, m in zip(parts, moved)}})
    check(whole)
    return whole

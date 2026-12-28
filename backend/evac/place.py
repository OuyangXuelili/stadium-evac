"""Định dạng chung cho mọi nơi cần sơ tán. Lõi (core.py) chỉ đọc định dạng này, không biết nơi đó là
khán đài hay khu đô thị. Mỗi loại nơi có một bộ chuyển ghi ra định dạng này, ví dụ from_stand.py.

Độ dài tính bằng mét, thời gian bằng giây.

Nhận: dữ liệu của bộ chuyển. Trả: Place: vùng, điểm, đoạn, đích, người."""
import heapq
import math
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field

from shapely import Point, Polygon


class PlaceError(ValueError):
    """Dữ liệu của nơi sơ tán không dùng được; nội dung viết cho người dùng đọc."""


@dataclass(frozen=True)
class Diem:
    toa_do: tuple[float, float]
    ban_kinh: float = 0.8  # còn cách chừng này thì tính là đã tới


@dataclass(frozen=True)
class Doan:
    """Một đoạn đi được, đi theo chiều tu -> den."""
    tu: str
    den: str
    rong: float
    loai: str = "phang"  # phang hoặc bac
    vung: list | None = None  # đường bao, để biết ai đang ở trong đoạn
    huong: str = ""  # bậc: len hoặc xuong; bỏ trống thì dùng he_so_tren_bac chung


@dataclass(frozen=True)
class Dich:
    diem: str  # điểm nút dẫn vào đích
    vung: list  # bước vào đây là đã an toàn


@dataclass(frozen=True)
class Nguoi:
    cho: tuple[float, float]  # đang ở đâu
    vao: tuple[float, float]  # đi thẳng tới đây trước, rồi mới theo đường
    khu: str
    duong: list[str]  # các đoạn phải qua, theo thứ tự
    dich: str
    nhom: str | None = None
    di_cung: int | None = None  # vị trí của người đi cùng trong danh sách nguoi
    tre: float = 0.0  # giây cộng thêm trước khi đi, ví dụ đi xuống cầu thang trong nhà
    than: float | None = None  # bán kính thân nếu khác người đi bộ, ví dụ xe lăn
    toc_do: float | None = None  # m/s đã biết trước, không rút theo nhóm
    khoi_hanh: float | None = None  # giây bắt đầu đi đã biết trước, không rút theo phản ứng chung


@dataclass(frozen=True)
class Place:
    ten: str
    loai: str
    vung: dict  # {"ngoai": đường bao, "lo": [các lỗ]}
    diem: dict[str, Diem]
    doan: dict[str, Doan]
    dich: dict[str, Dich]
    nguoi: list[Nguoi]
    thong_so: dict  # nhom, phan_ung, toc_do_..., đã bỏ phần nguồn
    chan: list[str] = field(default_factory=list)  # đoạn hoặc đích không dùng được
    moc: float | None = None
    gia_lap: bool = False
    nguon: dict = field(default_factory=dict)  # nguồn của mặt bằng, số người, thông số
    ve: dict = field(default_factory=dict)  # phần kèm theo để vẽ hình và chạy cả tầng (tier.py); lõi không đọc

    @property
    def area(self) -> Polygon:
        return Polygon(self.vung["ngoai"], self.vung["lo"])

    def to_dict(self) -> dict:
        return asdict(self)


def from_dict(d: dict) -> Place:
    try:
        return Place(**d | {
            "diem": {k: Diem(tuple(v["toa_do"]), v["ban_kinh"]) for k, v in d["diem"].items()},
            "doan": {k: Doan(**v) for k, v in d["doan"].items()},
            "dich": {k: Dich(**v) for k, v in d["dich"].items()},
            "nguoi": [Nguoi(**v | {"cho": tuple(v["cho"]), "vao": tuple(v["vao"])}) for v in d["nguoi"]]})
    except (KeyError, TypeError) as e:
        raise PlaceError(f"Dữ liệu thiếu hoặc thừa trường: {e}") from e


def ring(shape) -> dict:
    return {"ngoai": [tuple(p) for p in shape.exterior.coords], "lo": [[tuple(p) for p in h.coords] for h in shape.interiors]}


def length(place: Place, name: str) -> float:
    s = place.doan[name]
    return math.dist(place.diem[s.tu].toa_do, place.diem[s.den].toa_do)


def find_routes(place: Place) -> dict[str, tuple[list[str], str]]:
    """{điểm: (các đoạn phải qua, đích)}: đường nhanh nhất tới đích còn mở, tính theo tốc độ lúc vắng.
    Điểm không có trong kết quả là điểm không có đường ra."""
    slow, shut = place.thong_so["he_so_tren_bac"], set(place.chan)
    into = defaultdict(list)
    for name, s in place.doan.items():
        if name not in shut:
            into[s.den].append((s.tu, length(place, name) / (slow if s.loai == "bac" else 1), name))
    queue = [(0.0, g.diem, [], name) for name, g in sorted(place.dich.items()) if name not in shut]
    heapq.heapify(queue)
    found = {}
    while queue:
        cost, node, route, goal = heapq.heappop(queue)
        if node in found:
            continue
        found[node] = route, goal
        for before, step, name in into[node]:
            if before not in found:
                heapq.heappush(queue, (cost + step, before, [name, *route], goal))
    return found


def check(place: Place) -> None:
    """Báo mọi lỗi cùng lúc, bằng câu người dùng hiểu được."""
    errors = []
    names = set(place.diem)
    if unknown := set(place.chan) - set(place.doan) - set(place.dich):
        errors.append(f"Phần bị chặn không có trong bản vẽ: {', '.join(sorted(unknown))}")
    for name, s in place.doan.items():
        if not {s.tu, s.den} <= names:
            errors.append(f"Đoạn {name} nối tới điểm không có")
        if s.loai not in ("phang", "bac"):
            errors.append(f"Đoạn {name} có loại lạ: {s.loai}")
        if s.huong not in ("", "len", "xuong"):
            errors.append(f"Đoạn {name} có chiều đi lạ: {s.huong}")
        if s.rong < 0.8:
            errors.append(f"Đoạn {name} chỉ rộng {s.rong:.2f} m, cần ít nhất 0,8 m".replace(".", ","))
    for name, g in place.dich.items():
        if g.diem not in names:
            errors.append(f"Đích {name} gắn vào điểm không có")
    if not place.nguoi:
        errors.append("Không có ai để sơ tán")
    shut, lost = set(place.chan), Counter()
    groups = place.thong_so["nhom"]
    if odd := {p.nhom for p in place.nguoi if p.nhom is not None} - set(groups):
        errors.append(f"Nhóm không có trong file thông số: {', '.join(sorted(odd))}")
    for p in place.nguoi:
        if p.dich not in place.dich or p.dich in shut or not p.duong or any(d not in place.doan or d in shut for d in p.duong):
            lost[p.khu] += 1
    errors += [f"{khu}: {n} người không có đường ra" for khu, n in sorted(lost.items())]
    area = place.area
    if not area.is_valid or area.is_empty:
        errors.append("Vùng đi được bị tự cắt hoặc rỗng")
    elif outside := Counter(p.khu for p in place.nguoi if not area.covers(Point(p.cho))):
        errors += [f"{khu}: {n} người đứng ngoài vùng đi được" for khu, n in sorted(outside.items())]
    if errors:
        raise PlaceError("\n".join(errors))

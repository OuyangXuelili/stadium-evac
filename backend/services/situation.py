"""Phần tình huống của một kịch bản: vùng cháy, vật rơi, cửa đóng bớt cánh, ai được ra trước, khu nào đi cửa nào.

Nhận: vùng cháy hoặc chỗ vật rơi, bề rộng cửa còn lại, thứ tự ra. Trả: tình huống đã kiểm, hoặc lỗi 422."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator

from evac import fire, incident as fallen
from evac.stand import Stand
from evac.zones import crossing, exit_choices, suggest_plan, zone_of

NEEDY = ("assisted", "wheelchair")
MIN_DOOR = 0.8  # mét, cùng mức với evac/drawing.py


class Incident(BaseModel):
    """Vật rơi khi cháy, chặn một khoảng lối bậc. Hàng 1 gần lối ra nhất. Không mô phỏng lửa, khói, nhiệt.
    Tên trường giống evac/incident.py để truyền thẳng sang engine."""
    model_config = ConfigDict(extra="forbid")
    aisle: int = Field(ge=1, le=40)
    row_from: int = Field(ge=1, le=100)
    row_to: int = Field(ge=1, le=100)
    at: float = Field(120, ge=1, le=1800)  # giây sau hiệu lệnh

    def area(self, stand: Stand):
        return fallen.fallen_area(stand, self.for_engine())

    def for_engine(self, led: bool = False) -> fallen.Incident:
        return fallen.Incident(**self.model_dump(), led=led)

    def aisles(self, stand: Stand) -> set[int]:
        return {self.aisle}


class Fire(BaseModel):
    """Vùng cháy chọn trên mặt bằng, không đi qua được từ giây at. Chỉ là mất lối đi: không mô phỏng lửa lan, khói, nhiệt, ngạt."""
    model_config = ConfigDict(extra="forbid")
    kind: Literal["fire"]
    left: float  # mét, theo trục ngang của mặt bằng
    right: float
    row_from: int = Field(ge=1, le=100)
    row_to: int = Field(ge=1, le=100)
    at: float = Field(60, ge=1, le=1800)  # giây sau hiệu lệnh
    see: float = Field(fire.SEE, ge=1, le=50)  # mét, tới gần chừng này thì biết lối đã bị chặn

    def area(self, stand: Stand):
        return fire.fire_area(stand, self.for_engine())

    def for_engine(self, led: bool = False) -> fire.Fire:
        return fire.Fire(**self.model_dump(exclude={"kind"}))

    def aisles(self, stand: Stand) -> set[int]:
        """Lối bậc của khu có cháy; cháy giữa hai lối thì lấy lối gần nhất."""
        return set(fire.aisles_hit(stand, self.for_engine())) or {lane_of(stand, (self.left + self.right) / 2)}


Hazard = Fire | Incident
_HAZARD = TypeAdapter(Hazard)


def hazard(saved: dict | None) -> Hazard | None:
    """Đọc lại sự cố đã lưu cùng kịch bản."""
    return _HAZARD.validate_python(saved) if saved else None


class Narrowed(BaseModel):
    """Cửa chỉ mở một phần, ví dụ đóng một cánh. side là phía còn mở."""
    model_config = ConfigDict(extra="forbid")
    door: str
    width: float = Field(ge=MIN_DOOR, le=20)
    side: Literal["trai", "phai"] = "trai"


Tier = Literal["nguy_hiem", "khuyet_tat", "vip"]


class Priority(BaseModel):
    """Ai được báo ra trước. Mỗi mức là một danh sách nhóm đi cùng lúc; ai không thuộc mức nào thì đi ở mức cuối.

    Mặc định theo hai hướng dẫn: khu có cháy và người khó đi lại ra cùng đợt đầu (London Fire Brigade, Policy 120,
    mục 6.10 và 6.11); người gần nơi báo cháy nhất ra ngay, người khuyết tật được báo từ đợt đầu (HM Government, Fire
    safety risk assessment: large places of assembly, trang 57). Không hướng dẫn nào đã đọc cho khách VIP ra trước, nên
    "vip" chỉ để chạy so sánh. head_start không có giá trị mặc định vì chưa có nguồn: phải ghi rõ và thử nhiều mức."""
    model_config = ConfigDict(extra="forbid")
    order: list[list[Tier]] = Field([["nguy_hiem", "khuyet_tat"]], min_length=1)
    head_start: float = Field(gt=0, le=300)  # giây: mỗi mức sau được báo chậm hơn mức trước chừng này

    @model_validator(mode="after")
    def check(self):
        names = [t for level in self.order for t in level]
        if len(set(names)) != len(names) or not all(self.order):
            raise ValueError("Thứ tự ưu tiên có mức trống hoặc bị lặp")
        at = {t: i for i, level in enumerate(self.order) for t in level}
        if at.get("nguy_hiem", 0):
            raise ValueError("Người ở khu có cháy phải ra ở đợt đầu")
        if "vip" in at and any(at["vip"] <= i for t, i in at.items() if t != "vip"):
            raise ValueError("Khách VIP không được xếp trước hay ngang người ở khu có cháy và người khuyết tật")
        return self


def narrow(spec: dict, narrowed: list[dict]) -> dict:
    """Mặt bằng sau khi đóng bớt cánh cửa. Số ghế và thứ tự ghế không đổi."""
    if not narrowed:
        return spec
    if "doors" not in spec or "concourse" not in spec:
        raise ValueError("Chỉ đóng bớt cánh cửa được trên mặt bằng đọc từ bản vẽ")
    doors, done = [list(d) for d in sorted(spec["doors"])], set()
    for n in narrowed:
        if n["door"] not in {str(i + 1) for i in range(len(doors))} or n["door"] in done:
            raise ValueError(f"Cửa {n['door']} không có trong mặt bằng hoặc bị khai hai lần")
        done.add(n["door"])
        left, right = doors[int(n["door"]) - 1]
        if n["width"] >= right - left:
            raise ValueError(f"Cửa {n['door']} rộng {right - left:.2f} m, phần còn mở phải nhỏ hơn")
        doors[int(n["door"]) - 1] = [left, left + n["width"]] if n["side"] == "trai" else [right - n["width"], right]
    return spec | {"doors": doors}


def lane_of(stand: Stand, x: float) -> int:
    """Lối bậc gần nhất, đánh số từ 1."""
    return min(range(len(stand.lanes)), key=lambda i: abs(stand.lanes[i] - x)) + 1


def rank(stand: Stand, crowd: list[dict], priority: Priority | None, incident: Hazard | None) -> list[int]:
    """Mức của từng người, 0 đi trước. Hai người đi cùng nhau luôn cùng mức, lấy mức cao hơn.
    crowd: các dòng có seat, group, mate, seat_class."""
    if priority is None:
        return [0] * len(crowd)
    if any("nguy_hiem" in names for names in priority.order) and not incident:
        raise ValueError("Ưu tiên người gần nguy hiểm thì kịch bản phải có chỗ cháy")
    if any("vip" in names for names in priority.order) and all(p["seat_class"] != "vip" for p in crowd):
        raise ValueError("Khán giả không có ai ở khu VIP nên không ưu tiên VIP được")
    near = incident.aisles(stand) if incident else set()
    # khu có cháy = khối dùng chung lối bậc bị chặn. Các hướng dẫn lấy cả tầng cháy, không cho khoảng cách mét nào
    tests = {"nguy_hiem": lambda p: lane_of(stand, stand.seats[p["seat"]][0]) in near,
             "khuyet_tat": lambda p: p["group"] in NEEDY, "vip": lambda p: p["seat_class"] == "vip"}
    level = {p["seat"]: next((i for i, names in enumerate(priority.order) if any(tests[t](p) for t in names)), len(priority.order))
             for p in crowd}
    found = [min(level[p["seat"]], level.get(p["mate"], level[p["seat"]])) for p in crowd]
    if len(set(found)) == 1:
        raise ValueError("Mọi người đều cùng một mức nên không có ai ra trước. Hãy đổi thứ tự")
    return found


def door_plan(stand: Stand, opened: list[str], here, seats: list) -> dict[str, str]:
    """Phiếu đề xuất, có xét cửa riêng của từng khu. seats: các dòng (idx, area, seat_class, doors).

    Khu có cửa riêng thì đi cửa đó. Cửa riêng bị chặn hết thì sang cửa kề bên của khu khác.
    here: chỗ ngồi của khán giả; None = kín ghế."""
    plan = suggest_plan(stand, opened, here)
    if not any(r.doors for r in seats):
        return plan
    own: dict[str, set] = {}
    for r in seats:
        own.setdefault(zone_of(stand, *stand.seats[r.idx]), set()).add(tuple(r.doors or ()))
    choices, centre = exit_choices(stand, opened), {}
    for r in seats:
        x, y = stand.seats[r.idx]
        centre.setdefault(zone_of(stand, x, y), []).append(x)
    allowed = {}
    for zone, sets in own.items():
        wanted = {d for s in sets for d in s} if all(sets) else set()  # một phần khu không có cửa riêng thì không ép
        allowed[zone] = [d for d in choices[zone] if d in wanted] or choices[zone]

    def nearest(zone):
        x = sum(centre[zone]) / len(centre[zone])
        return min(allowed[zone], key=lambda d: abs(stand.exits[d].centroid.x - x))
    fixed = {z: d if d in allowed[z] else nearest(z) for z, d in plan.items()}
    return {z: nearest(z) for z in plan} if crossing(stand, fixed) else fixed

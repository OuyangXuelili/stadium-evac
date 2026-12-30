"""Hợp đồng dữ liệu giữa database và engine. Engine chỉ nhận gói này, không đọc database.

Đổi engine thì viết thêm một hàm chuyển như for_engine(), các bước nhập liệu phía trước giữ nguyên.
Đổi ý nghĩa một trường thì tăng VERSION.

Nhận: khán giả đã chốt và kịch bản trong database. Trả: gói dữ liệu có phiên bản, và danh sách Person cho engine."""
import hashlib
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from evac.layout.wheelchair import places

from audience.headcount import left_waiting
from stands.spec import stand_of
from .situation import Hazard, Narrowed, Priority, hazard, narrow, rank

VERSION = 1
HASHED = {"standard": "thuong", "wheelchair": "xe_lan"}  # chữ dùng khi tính mã băm, xem fingerprint


class Member(BaseModel):
    model_config = ConfigDict(extra="forbid")
    seat: int = Field(ge=0)  # vị trí trong spec["seats"]
    group: Literal["adult", "young", "older", "child", "assisted", "wheelchair"]
    mate: int | None = None  # ghế của người đi cùng
    area: str
    seat_class: Literal["vip", "standard", "wheelchair"]
    rank: int = Field(0, ge=0)  # 0 ra trước; không ưu tiên thì ai cũng 0


class AreaInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    seat_class: Literal["vip", "standard", "wheelchair"]
    doors: list[str]  # cửa riêng; rỗng = cửa nào cũng được
    step_free: bool
    time_limit: float | None = Field(None, gt=0)  # giây tối đa của khu


class EngineInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: Literal[1] = VERSION
    spec: dict  # mặt bằng, đơn vị mét, đã đóng bớt cánh cửa nếu có
    blocked: list[str]
    people: int = Field(ge=0)  # số người đi bộ, không gồm các cặp trong khoang
    audience: list[Member] | None  # None: chưa có danh sách, engine tự chọn ghế theo seed
    waiting: list[Member] = []  # chờ nhân viên hỗ trợ, không được mô phỏng
    # số xe lăn có mặt trong khoang, mỗi xe kèm một người. Bỏ trống là đầy khoang, và không ghi ra để mã băm cũ giữ nguyên
    chairs: int | None = Field(None, ge=0, exclude_if=lambda v: v is None)
    areas: list[AreaInput] = []
    narrowed: list[Narrowed] = []  # ghi lại để đối chiếu, spec đã tính rồi
    incident: Hazard | None = None
    priority: Priority | None = None

    @model_validator(mode="after")
    def check(self):
        stand = stand_of(self.spec)
        if set(self.blocked) - set(stand.exits) or not set(stand.exits) - set(self.blocked):
            raise ValueError("Cửa bị chặn không có trong mặt bằng, hoặc không còn cửa nào mở")
        if self.people > len(stand.seats):
            raise ValueError("Số người nhiều hơn số ghế")
        if self.incident:
            self.incident.area(stand)
        if self.chairs is not None and self.chairs > places(stand):
            raise ValueError(f"Có {self.chairs} xe lăn nhưng các khoang chỉ có {places(stand)} chỗ")
        if not self.people and (self.audience != [] or not (self.chairs or self.waiting)):
            raise ValueError("Chưa có khán giả")
        if self.audience is None:
            if self.priority:
                raise ValueError("Muốn đặt thứ tự ưu tiên thì kịch bản phải dùng danh sách khán giả đã chốt")
            return self
        if self.people != len(self.audience):
            raise ValueError("Số người không khớp danh sách khán giả")
        everyone = [*self.audience, *self.waiting]
        mates = {p.seat: p.mate for p in everyone}
        if len(mates) != len(everyone) or max(mates, default=-1) >= len(stand.seats):
            raise ValueError("Danh sách khán giả có ghế trùng hoặc ghế không tồn tại")
        if {p.area for p in everyone} - {a.name for a in self.areas}:
            raise ValueError("Khán giả ngồi ở khu không có trong mặt bằng")
        for group in (self.audience, self.waiting):
            here = {p.seat for p in group}
            if any(p.mate is not None and (p.mate not in here or mates[p.mate] != p.seat) for p in group):
                raise ValueError("Cặp đi cùng không khớp hai chiều")
        return self

    def fingerprint(self) -> str:
        """Hai gói cùng mã băm thì cùng dữ liệu, nên cùng seed và cùng lõi sẽ ra cùng kết quả.
        Hạng ghế băm bằng chữ của bản đầu, để phương án đã chạy từ trước không bị coi là khác dữ liệu."""
        data = self.model_dump()
        for one in (*(data["audience"] or []), *data["waiting"], *data["areas"]):
            one["seat_class"] = HASHED.get(one["seat_class"], one["seat_class"])
        text = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(text.encode()).hexdigest()

    def for_engine(self) -> dict:
        """Dạng mà jobs.execute và evac.simulate đang đọc."""
        return {"spec": self.spec, "blocked": self.blocked, "people": self.people, "audience": self.audience and [
            {"seat": p.seat, "group": p.group, "mate": p.mate,
             "delay": p.rank * self.priority.head_start if self.priority else 0.0} for p in self.audience],
            # cùng thứ tự với audience, để tính kết quả theo khu, theo hạng vé, theo mức ưu tiên
            "marks": self.audience and [{"areas": p.area, "classes": p.seat_class, "ranks": str(p.rank)} for p in self.audience],
            "limits": {a.name: a.time_limit for a in self.areas if a.time_limit},
            "incident": self.incident and self.incident.model_dump(), "priority": self.priority and self.priority.model_dump(), "chairs": self.chairs}


def build(spec: dict, blocked: list[str], people: int, crowd: list[dict] | None, walking: list[dict] | None, seats,
          areas: list[dict], narrowed: list[dict] | None = None, incident: dict | None = None,
          priority: Priority | None = None, chairs: int | None = None) -> EngineInput:
    """crowd: mọi khán giả đã chốt; walking: phần engine mô phỏng được; seats: các dòng của dataset.seats.
    chairs: số xe lăn ở trong khoang."""
    common = {"spec": narrow(spec, narrowed or []), "blocked": blocked, "people": people, "areas": areas,
              "narrowed": narrowed or [], "incident": incident, "priority": priority, "chairs": chairs}
    if crowd is None:
        return EngineInput(**common, audience=None)
    where = {r.idx: {"area": r.area, "seat_class": r.seat_class} for r in seats}
    moving, staying = {p["seat"] for p in walking}, {p["seat"] for p in left_waiting(crowd, chairs)}
    crowd = [p | where[p["seat"]] for p in crowd]
    found = rank(stand_of(common["spec"]), crowd, priority, hazard(incident))
    crowd = [p | {"rank": r} for p, r in zip(crowd, found)]
    return EngineInput(**common, audience=[p for p in crowd if p["seat"] in moving],
                       waiting=[p for p in crowd if p["seat"] in staying])

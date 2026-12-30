"""Mô tả mặt bằng người dùng gửi lên: nhập kích thước, đọc từ bản vẽ DXF, hoặc khán đài có cầu thang giữa hàng ghế.

Nhận: mô tả mặt bằng hoặc file DXF. Trả: mô tả đã kiểm, và mặt bằng dựng sẵn để mô phỏng (stand_of)."""
import json
from functools import lru_cache
from typing import Annotated

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Discriminator, Field, Tag, ValidationError, model_validator

from evac.layout.drawing import ROLES, UNITS, DrawingError, convert, guess, read, stand_from
from evac.layout.stand import Stand

MAX_PEOPLE = 5000


@lru_cache(8)
def _built(text: str) -> Stand:
    return stand_from(json.loads(text))


def stand_of(spec: dict) -> Stand:
    """Mặt bằng từ mô tả đã lưu. Dùng lại bản đã dựng, vì khán đài lớn mất vài giây."""
    return _built(json.dumps(spec, sort_keys=True))


class Spec(BaseModel):
    """Mặt bằng từ các kích thước nhập tay."""
    model_config = ConfigDict(extra="forbid")
    rows: int = Field(10, ge=2, le=40)
    aisles: int = Field(4, ge=1, le=12)
    seats_per_side: int = Field(6, ge=1, le=14)  # FIFA: khoảng 28 ghế giữa hai lối đi
    aisle_width: float = Field(1.2, ge=1.2, le=3)
    concourse_depth: float = Field(5, ge=2, le=20)
    doors: int = Field(4, ge=1, le=12)
    door_width: float = Field(1.2, ge=0.9, le=6)

    @model_validator(mode="after")
    def check(self):
        if self.rows * self.aisles * self.seats_per_side * 2 > MAX_PEOPLE:
            raise ValueError(f"Khán đài vượt quá {MAX_PEOPLE} chỗ")
        width = self.aisles * (self.aisle_width + self.seats_per_side + 0.6)
        if self.doors * (self.door_width + 0.5) > width:
            raise ValueError("Các cửa quá rộng hoặc quá nhiều so với chiều dài khán đài")
        return self

    def build(self) -> Stand:
        return stand_of(self.model_dump())

    def door_names(self) -> list[str]:
        return [str(i + 1) for i in range(self.doors)]


Point = tuple[float, float]
Ring = Annotated[list[Point], Field(min_length=3, max_length=2000)]


class Bay(BaseModel):
    """Khoang xe lăn, mỗi chỗ gồm người dùng xe lăn và người đi cùng. Xem evac/wheelchair.py."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    left: float
    right: float
    rear: float = Field(ge=0)
    depth: float = Field(gt=0, le=20)
    lane: float
    lane_width: float
    wall: float
    places: int = Field(ge=1, le=50)
    door: str


class Drawing(BaseModel):
    """Mặt bằng đọc từ bản vẽ, đơn vị mét. Xem evac/drawing.py."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    source: str = Field("", max_length=120)
    concourse: Ring
    obstacles: list[Ring] = Field([], max_length=200)
    aisles: list[tuple[float, float, float]] = Field(min_length=1, max_length=40)
    seats: list[Point] = Field(min_length=1, max_length=MAX_PEOPLE)
    doors: list[Point] = Field(min_length=1, max_length=24)
    # không có khoang thì không ghi ra, để mô tả của các mặt bằng đã lưu giữ nguyên
    bays: list[Bay] = Field([], max_length=10, exclude_if=lambda v: not v)

    @model_validator(mode="after")
    def check(self):
        built = self.build()
        if self.bays:  # ghế nhường chỗ cho khoang: bỏ hẳn khỏi mô tả, để số thứ tự ghế ở web và ở lõi luôn là một
            self.seats = built.seats
        return self

    def build(self) -> Stand:
        return stand_of(self.model_dump(exclude={"source"}))

    def door_names(self) -> list[str]:
        return [str(i + 1) for i in range(len(self.doors))]


class Stairs(BaseModel):
    """Một cầu thang giữa hàng ghế. Xem evac/stairwell.py."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    x: float
    aisle: float
    width: float
    side: float
    mouth: float
    wall: float
    back: float
    landing: float


class Rear(BaseModel):
    """Đường hầm dự phòng ở đầu trên mỗi lối bậc, ra hành lang phía sau."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    width: float = Field(ge=0.8, le=5)
    length: float = Field(gt=0, le=50)
    hall: float = Field(gt=0, le=20)


class Wells(BaseModel):
    """Khán đài có cầu thang đi xuống nằm giữa các hàng ghế, đơn vị mét."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    source: str = Field("", max_length=120)
    width: float = Field(gt=2, le=400)
    top: float = Field(gt=2, le=100)
    row_clear: float = Field(0.55, ge=0.4, le=1.5)
    stairs: list[Stairs] = Field(min_length=1, max_length=2)
    rear: Rear | None = Field(None, exclude_if=lambda v: v is None)
    seats: list[Point] = Field(min_length=1, max_length=MAX_PEOPLE)

    @model_validator(mode="after")
    def check(self):
        self.build()
        return self

    def build(self) -> Stand:
        return stand_of(self.model_dump(exclude={"source"}))

    def door_names(self) -> list[str]:
        return [str(i + 1) for i in range(len(self.stairs))]


def _kind(v) -> str:
    if isinstance(v, dict):
        return "stairs" if "stairs" in v else "drawing" if "concourse" in v else "size"
    return "stairs" if isinstance(v, Wells) else "drawing" if isinstance(v, Drawing) else "size"


# chọn loại theo nội dung, để lỗi báo đúng chỗ thay vì lỗi của cả hai loại
AnySpec = Annotated[
    Annotated[Spec, Tag("size")] | Annotated[Drawing, Tag("drawing")] | Annotated[Wells, Tag("stairs")],
    Discriminator(_kind),
]


def import_drawing(name: str, data: bytes, mapping: dict | None, unit: str | None) -> dict:
    """Đọc file, trả về các layer và mặt bằng nếu đã đủ thông tin. Lỗi bản vẽ trả về cùng
    danh sách layer để người dùng chọn lại ngay."""
    try:
        layers, written = read(data)
    except DrawingError as e:
        raise HTTPException(422, str(e))
    mapping = {r: v for r, v in (mapping or guess(layers)).items() if r in ROLES}
    unit = unit if unit in UNITS else written
    result = {"layers": [{"name": n, "count": len(e)} for n, e in sorted(layers.items())],
              "mapping": mapping, "unit": unit, "drawing": None, "error": None}
    try:
        if not unit:
            raise DrawingError("Bản vẽ không ghi đơn vị. Hãy chọn đơn vị.")
        drawing = convert(layers, mapping, unit)
        result["drawing"] = Drawing(source=name[:120], **drawing).model_dump()
    except ValidationError as e:
        issue = e.errors()[0]
        result["error"] = (issue["msg"].removeprefix("Value error, ") if issue["type"] == "value_error"
                           else "Bản vẽ có quá nhiều chi tiết hoặc thiếu dữ liệu")
    except DrawingError as e:
        result["error"] = str(e)
    return result


class Situation(BaseModel):
    spec: AnySpec = Spec()
    blocked: list[str] = []

    @model_validator(mode="after")
    def check_doors(self):
        doors = set(self.spec.door_names())
        if unknown := set(self.blocked) - doors:
            raise ValueError(f"Không có cửa {', '.join(sorted(unknown))}")
        if not doors - set(self.blocked):
            raise ValueError("Phải còn ít nhất một cửa mở")
        self.blocked = sorted(set(self.blocked), key=int)
        return self

    def open_doors(self) -> list[str]:
        return [d for d in self.spec.door_names() if d not in self.blocked]

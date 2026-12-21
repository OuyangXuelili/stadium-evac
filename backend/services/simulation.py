import hashlib
import uuid
from datetime import UTC
from importlib.metadata import version
from pathlib import Path
from statistics import fmean
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Discriminator, Field, Tag, ValidationError, model_validator
from evac.drawing import ROLES, UNITS, DrawingError, build_drawing, convert, guess, read
from evac.stand import Stand, StandSpec, build_stand
from evac.viewer import ring
from evac.zones import suggest_plan, zone_sizes
from api.db import Option, Run

CORE = version("jupedsim") + "/" + hashlib.sha256(b"".join(
    p.read_bytes() for p in sorted((Path(__file__).parents[1] / "evac").glob("*.py"))
)).hexdigest()

MAX_PEOPLE = 5000


class Spec(BaseModel):
    """Mat bang tu cac kich thuoc nhap tay."""
    model_config = ConfigDict(extra="forbid")
    rows: int = Field(10, ge=2, le=40)
    aisles: int = Field(4, ge=1, le=12)
    seats_per_side: int = Field(6, ge=1, le=14)  # FIFA: khoang 28 ghe giua hai loi di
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
        return build_stand(StandSpec(**self.model_dump()))

    def door_names(self) -> list[str]:
        return [str(i + 1) for i in range(self.doors)]


Point = tuple[float, float]
Ring = Annotated[list[Point], Field(min_length=3, max_length=2000)]


class Drawing(BaseModel):
    """Mat bang doc tu ban ve, don vi met. Xem evac/drawing.py."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    source: str = Field("", max_length=120)
    concourse: Ring
    obstacles: list[Ring] = Field([], max_length=200)
    aisles: list[tuple[float, float, float]] = Field(min_length=1, max_length=40)
    seats: list[Point] = Field(min_length=1, max_length=MAX_PEOPLE)
    doors: list[Point] = Field(min_length=1, max_length=24)

    @model_validator(mode="after")
    def check(self):
        self.build()
        return self

    def build(self) -> Stand:
        return build_drawing(self.model_dump(exclude={"source"}))

    def door_names(self) -> list[str]:
        return [str(i + 1) for i in range(len(self.doors))]


# chon loai theo noi dung, de loi bao dung cho thay vi loi cua ca hai loai
AnySpec = Annotated[
    Annotated[Spec, Tag("size")] | Annotated[Drawing, Tag("drawing")],
    Discriminator(lambda v: "drawing" if isinstance(v, Drawing) or isinstance(v, dict) and "concourse" in v else "size"),
]


def import_drawing(name: str, data: bytes, mapping: dict | None, unit: str | None) -> dict:
    """Doc file, tra ve cac layer va mat bang neu da du thong tin. Loi ban ve tra ve cung
    danh sach layer de nguoi dung chon lai ngay."""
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


class OptionRequest(Situation):
    people: int | None = Field(None, ge=1)  # bo trong = kin ghe
    mode: Literal["nearest", "plan", "reroute"] = "nearest"
    plan: dict[str, str] | None = None  # bo trong khi mode = plan: dung de xuat cua he thong
    # so luot chay; moi phuong an deu dung seed 1..n de so sanh tung cap
    repeats: int = Field(3, ge=1, le=20)


def view(option: Option) -> dict:
    created = option.created
    if created.tzinfo is None:  # SQLite khong giu mui gio
        created = created.replace(tzinfo=UTC)
    runs = [{c.name: getattr(r, c.name) for c in Run.__table__.columns if c.name != "option_id"}
            for r in option.runs]
    return {"id": option.id, "created": created, "request": option.request, "people": option.people,
            "runs": runs, "stats": stats(runs)}


def stats(runs: list[dict]) -> dict | None:
    """Gop cac luot da thoat het. Luot con nguoi ket duoc dem rieng, khong tinh vao trung binh."""
    done = [dict(r["summary"], remaining=r["summary"].get("remaining", r.get("remaining", 0)))
            for r in runs if r["status"] == "done" and r["summary"] and "total_time" in r["summary"]]
    good = [d for d in done if not d["remaining"]]
    if not done:
        return None
    times = [d["total_time"] for d in good]
    return {
        "count": len(good),
        "stuck": len(done) - len(good),
        "total_time": {"mean": fmean(times), "min": min(times), "max": max(times)} if good else None,
        **{k: fmean(d[k] for d in good) if good and all(d.get(k) is not None for d in good) else None for k in ("half_time", "t95", "mean_wait", "peak_density")},
    }


def layout(body: Situation) -> dict:
    """Mat bang, cac khu va phieu phan luong de xuat (chua mo phong)."""
    stand = body.spec.build()
    return {
        "outline": ring(stand.walkable),
        "holes": [[[x, y] for x, y in h.coords] for h in stand.walkable.interiors],
        "aisles": [ring(a) for a in stand.aisles],
        "exits": {k: ring(v) for k, v in stand.exits.items()},
        "bounds": stand.walkable.bounds,
        "seats": stand.seats,
        "zones": zone_sizes(stand),
        "suggested": suggest_plan(stand, body.open_doors()),
    }


def build_option(body: OptionRequest, scenario) -> Option:
    stand = body.spec.build()
    seats = len(stand.seats)
    if body.people and body.people > seats:
        raise HTTPException(422, f"Khán đài chỉ có {seats} chỗ")
    request = body.model_dump(exclude={"repeats"})
    if body.mode != "plan":
        request["plan"] = None
    else:
        plan = body.plan or suggest_plan(stand, body.open_doors())
        if wrong := set(plan) - set(zone_sizes(stand)):
            raise HTTPException(422, f"Không có khu {', '.join(sorted(wrong))}")
        if wrong := set(plan.values()) - set(body.open_doors()):
            raise HTTPException(422, f"Phiếu dùng cửa không mở: {', '.join(sorted(wrong))}")
        if set(plan) != set(zone_sizes(stand)):
            raise HTTPException(422, "Cần chọn cửa cho mọi khu")
        request["plan"] = plan
    people = body.people or seats
    return Option(organization_id=scenario.organization_id, scenario_id=scenario.id,
                  id=uuid.uuid4().hex, request=request, people=people, runs=[
        Run(engine_version=CORE, id=uuid.uuid4().hex, seed=i + 1, remaining=people) for i in range(body.repeats)])

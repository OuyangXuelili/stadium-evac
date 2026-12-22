import hashlib
import json
import uuid
from datetime import UTC
from functools import lru_cache
from importlib.metadata import version
from pathlib import Path
from statistics import fmean
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Discriminator, Field, Tag, ValidationError, model_validator
from evac.drawing import ROLES, UNITS, DrawingError, convert, guess, read, stand_from
from evac.stand import Stand
from evac.viewer import ring
from evac.zones import crossing, exit_choices, nearest_plan, suggest_plan, zone_sizes
from db import Option, Run

CORE = version("jupedsim") + "/" + hashlib.sha256(b"".join(
    p.read_bytes() for p in sorted((Path(__file__).parents[1] / "evac").glob("*.py"))
)).hexdigest()

MAX_PEOPLE = 5000
MIN_RUNS = 10  # it hon thi chua ket luan va chua gui duyet


@lru_cache(8)
def _built(text: str) -> Stand:
    return stand_from(json.loads(text))


def stand_of(spec: dict) -> Stand:
    """Mat bang tu mo ta da luu. Dung lai ban da dung, vi khan dai lon mat vai giay."""
    return _built(json.dumps(spec, sort_keys=True))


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
        return stand_of(self.model_dump())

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
        return stand_of(self.model_dump(exclude={"source"}))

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


def view(option: Option, limit: float | None = None) -> dict:
    created = option.created
    if created.tzinfo is None:  # SQLite khong giu mui gio
        created = created.replace(tzinfo=UTC)
    runs = [{c.name: getattr(r, c.name) for c in Run.__table__.columns if c.name != "option_id"}
            for r in option.runs]
    request = {k: v for k, v in option.request.items() if k != "spec"}
    result = stats(runs)
    return {"id": option.id, "created": created, "request": request, "people": option.people,
            "runs": runs, "stats": result, "verdict": verdict(runs, result, limit)}


def stats(runs: list[dict]) -> dict | None:
    """Gop cac luot da thoat het. Luot con nguoi ket duoc dem rieng, khong tinh vao trung binh."""
    done = [dict(r["summary"], remaining=r["summary"].get("remaining", r.get("remaining", 0)))
            for r in runs if r["status"] == "done" and r["summary"] and "total_time" in r["summary"]]
    good = [d for d in done if not d["remaining"]]
    if not done:
        return None

    def spread(times):
        return {"mean": fmean(times), "min": min(times), "max": max(times)}

    groups = {}
    for name in (good[0].get("groups") or {}) if good else {}:
        each = [d["groups"][name] for d in good]
        groups[name] = {"people": each[0]["people"], "total_time": spread([g["total_time"] for g in each]),
                        "t95": fmean(g["t95"] for g in each)}
    pairs = [d["pairs"] for d in good if d.get("pairs")]
    return {
        "count": len(good),
        "stuck": len(done) - len(good),
        "total_time": spread([d["total_time"] for d in good]) if good else None,
        "groups": groups,
        "pairs": {"count": pairs[0]["count"], "max_gap": max(p["max_gap"] for p in pairs),
                  "apart": max(p["apart"] for p in pairs)} if pairs else None,
        **{k: fmean(d[k] for d in good) if good and all(d.get(k) is not None for d in good) else None
           for k in ("half_time", "t95", "mean_wait", "peak_density")},
    }


def verdict(runs: list[dict], result: dict | None, limit: float | None) -> dict:
    """Ket luan cua mot phuong an. Dat khi du so luot va luot nao cung thoat het trong moc thoi gian."""
    times = [r["summary"]["total_time"] for r in runs
             if r["status"] == "done" and r["summary"] and not r["summary"].get("remaining")]
    within = sum(t <= limit for t in times) if limit else None
    if any(r["status"] in ("queued", "running") for r in runs):
        state = "running"
    elif result and result["stuck"]:
        state = "stuck"
    elif not times or len(times) < len(runs):
        state = "failed"
    elif limit and within < len(times):
        state = "over"
    elif len(times) < MIN_RUNS:
        state = "few"
    else:
        state = "ok" if limit else "done"
    return {"state": state, "limit": limit, "within": within, "count": len(times), "needed": MIN_RUNS}


def layout(body: Situation) -> dict:
    return describe_layout(body.spec.build(), body.open_doors())


def describe_layout(stand: Stand, opened: list[str], seats: list[int] | None = None) -> dict:
    """Mat bang, cac khu va phieu phan luong de xuat (chua mo phong). seats: ghe co nguoi."""
    here = None if seats is None else [stand.seats[i] for i in seats]
    return {
        "outline": ring(stand.walkable),
        "holes": [[[x, y] for x, y in h.coords] for h in stand.walkable.interiors],
        "aisles": [ring(a) for a in stand.aisles],
        "exits": {k: ring(v) for k, v in stand.exits.items()},
        "bounds": stand.walkable.bounds,
        "seats": stand.seats if here is None else here,
        "tunnels": stand.tunnels,
        "zones": zone_sizes(stand, here),
        "usual": nearest_plan(stand, opened),
        "choices": exit_choices(stand, opened),
        "suggested": suggest_plan(stand, opened, here),
    }


def check_plan(stand: Stand, plan: dict[str, str], opened: list[str]) -> None:
    zones = set(zone_sizes(stand))
    if wrong := set(plan) - zones:
        raise HTTPException(422, f"Không có khu {', '.join(sorted(wrong))}")
    if wrong := set(plan.values()) - set(opened):
        raise HTTPException(422, f"Phiếu dùng cửa không mở: {', '.join(sorted(wrong))}")
    if set(plan) != zones:
        raise HTTPException(422, "Cần chọn cửa cho mọi khu")
    allowed = exit_choices(stand, opened)
    if any(plan[z] not in allowed[z] for z in plan):
        raise HTTPException(422, "Phiếu bắt một khu đi vượt qua lối bậc đang mở. Hãy chọn lối gần hơn.")
    if crossing(stand, plan):
        raise HTTPException(422, "Phiếu bắt hai khu đi ngược chiều trong cùng hàng ghế. Hãy chọn lại.")


def build_option(body: OptionRequest, scenario, audience: list[dict] | None = None) -> Option:
    stand, opened = body.spec.build(), body.open_doors()
    seats = len(stand.seats)
    if body.people and body.people > seats:
        raise HTTPException(422, f"Khán đài chỉ có {seats} chỗ")
    if stand.tunnels and body.mode == "reroute":
        raise HTTPException(422, "Khán đài này không đổi lối ra được sau khi đã vào lối bậc")
    request = body.model_dump(exclude={"repeats", "spec"}) | {"plan": None}
    if body.mode == "plan":
        here = audience and [stand.seats[p["seat"]] for p in audience]
        request["plan"] = body.plan or suggest_plan(stand, opened, here)
        check_plan(stand, request["plan"], opened)
    people = body.people or seats
    return Option(organization_id=scenario.organization_id, scenario_id=scenario.id,
                  id=uuid.uuid4().hex, request=request, people=people, runs=[
        Run(engine_version=CORE, id=uuid.uuid4().hex, seed=i + 1, remaining=people) for i in range(body.repeats)])

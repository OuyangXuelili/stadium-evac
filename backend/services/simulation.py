"""Nối web với engine: kiểm mặt bằng và yêu cầu chạy, đọc bản vẽ, gộp kết quả nhiều lượt.

Nhận: mô tả mặt bằng, file DXF, các lượt đã chạy. Trả: hình vẽ, phiếu đề xuất, phương án mới, số liệu gộp. CORE là mã của lõi mô phỏng."""
import hashlib
import json
import uuid
from dataclasses import asdict
from datetime import UTC
from functools import lru_cache
from pathlib import Path
from statistics import fmean
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Discriminator, Field, Tag, ValidationError, model_validator
from evac.drawing import ROLES, UNITS, DrawingError, convert, guess, read, stand_from
from evac.engine import VERSION
from evac.stand import Stand
from evac.viewer import ring
from evac.zones import crossing, exit_choices, nearest_plan, suggest_plan, zone_sizes
from evac import cameras
from evac.hotspots import combine
from db import Option, Run
from .situation import Hazard, Priority, has_fallen
from .acceptance import MAX_RUNS, MIN_RUNS, conclude

# lõi gồm cả file thông số: đổi một con số cũng là lõi khác
CORE = VERSION + "/" + hashlib.sha256(b"".join(
    p.read_bytes() for p in sorted((Path(__file__).parents[1] / "evac").rglob("*")) if p.suffix in (".py", ".json")
)).hexdigest()

MAX_PEOPLE = 5000


@lru_cache(8)
def _built(text: str) -> Stand:
    return stand_from(json.loads(text))


def stand_of(spec: dict) -> Stand:
    """Mặt bằng từ mô tả đã lưu. Dùng lại bản đã dựng, vì khán đài lớn mất vài giây."""
    return _built(json.dumps(spec, sort_keys=True))


@lru_cache(8)
def _cameras(text: str) -> dict:
    return cameras.place(_built(text))


def cameras_of(spec: dict) -> dict:
    """Danh sách camera cho mặt bằng này. Giữ lại kết quả vì chỉ phụ thuộc mặt bằng."""
    return _cameras(json.dumps(spec, sort_keys=True))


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


class Wells(BaseModel):
    """Khán đài có cầu thang đi xuống nằm giữa các hàng ghế, đơn vị mét."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    source: str = Field("", max_length=120)
    width: float = Field(gt=2, le=400)
    top: float = Field(gt=2, le=100)
    row_clear: float = Field(0.55, ge=0.4, le=1.5)
    stairs: list[Stairs] = Field(min_length=1, max_length=2)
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


class OptionRequest(Situation):
    people: int | None = Field(None, ge=1)  # bỏ trống = kín ghế
    mode: Literal["nearest", "plan", "reroute", "led"] = "nearest"
    incident: Hazard | None = None  # vùng cháy hoặc vật rơi, lấy từ kịch bản
    plan: dict[str, str] | None = None  # bỏ trống khi mode = plan: dùng đề xuất của hệ thống
    priority: Priority | None = None  # ai được ra trước; bỏ trống = không ưu tiên ai
    # số lượt chạy; mọi phương án đều dùng seed 1..n để so sánh từng cặp
    repeats: int = Field(3, ge=1, le=MAX_RUNS)


def view(option: Option, limit: float | None = None) -> dict:
    created = option.created
    if created.tzinfo is None:  # SQLite không giữ múi giờ
        created = created.replace(tzinfo=UTC)
    created = created.astimezone(UTC)  # PostgreSQL trả giờ theo múi giờ của máy
    runs = [{c.name: getattr(r, c.name) for c in Run.__table__.columns if c.name not in ("option_id", "owner", "beat", "later")}
            for r in option.runs]
    request = {k: v for k, v in option.request.items() if k != "spec"}
    result = stats(runs)
    return {"id": option.id, "created": created, "request": request, "people": option.people, "input_hash": option.input_hash,
            "runs": runs, "stats": result, "verdict": verdict(runs, result, limit)}


def stats(runs: list[dict]) -> dict | None:
    """Gộp các lượt đã thoát hết. Lượt còn người kẹt được đếm riêng, không tính vào trung bình."""
    done = [dict(r["summary"], remaining=r["summary"].get("remaining", r.get("remaining", 0)))
            for r in runs if r["status"] == "done" and r["summary"] and "total_time" in r["summary"]]
    good = [d for d in done if not d["remaining"]]
    if not done:
        return None

    fallen = [d["incident"] for d in done if d.get("incident")]

    def spread(times):
        return {"mean": fmean(times), "min": min(times), "max": max(times)}

    def split(kind):
        """Kết quả tách theo groups (nhóm người), areas (khu), classes (hạng vé), ranks (mức ưu tiên)."""
        # có vật rơi thì lượt nào cũng có thể còn người bị trúng hoặc cô lập: vẫn tính người ra được, ghi rõ còn bao nhiêu
        pool = done if fallen else good
        if not pool or not all(d.get(kind) for d in pool):
            return {}
        result = {}
        for name, first in pool[0][kind].items():
            each = [d[kind][name] for d in pool]
            if any(e["total_time"] is None for e in each):
                continue
            result[name] = {"people": first["people"], "total_time": spread([e["total_time"] for e in each]),
                            "t95": fmean(e["t95"] for e in each), "remaining": fmean(e["remaining"] for e in each),
                            **{k: fmean(e[k] for e in each) for k in ("speed", "start", "switched", "paired", "apart") if all(k in e for e in each)}}
            if first.get("limit"):  # khu có thời hạn riêng: đạt khi ai cũng ra và lượt chậm nhất vẫn trong thời hạn
                result[name] |= {"limit": first["limit"], "within": all(
                    not e["remaining"] and e["total_time"] <= first["limit"] for e in each)}
        return result
    pairs = [d["pairs"] for d in good if d.get("pairs")]
    spots = [d["hotspots"] for d in done if d.get("hotspots") is not None]
    return {
        "hotspots": combine(spots) if spots else None,
        "incident": {"runs": len(fallen), **{k: fmean(f[k] for f in fallen) for k in ("hit", "cut_off", "rerouted", "last_out")},
                     "last_max": max(f["last_out"] for f in fallen),
                     "exposure": {k: fmean(f["exposure"][k] for f in fallen) for k in fallen[0]["exposure"]} if all(f.get("exposure") for f in fallen) else None,
                     } if fallen else None,
        "chairs": next((d["chairs"] for d in done if d.get("chairs")), None),  # chỗ xe lăn, và bao nhiêu xe phải chờ nhân viên
        "count": len(good),
        "stuck": len(done) - len(good),
        "total_time": spread([d["total_time"] for d in good]) if good else None,
        **{kind: split(kind) for kind in ("groups", "areas", "classes", "ranks")},
        "pairs": {"count": pairs[0]["count"], "max_gap": max(p["max_gap"] for p in pairs),
                  "apart": max(p["apart"] for p in pairs)} if pairs else None,
        **{k: fmean(d[k] for d in good) if good and all(d.get(k) is not None for d in good) else None
           for k in ("half_time", "t95", "mean_wait", "peak_density")},
    }


def verdict(runs: list[dict], result: dict | None, limit: float | None) -> dict:
    """Một kết luận cho mỗi phương án. Cách tính nằm trong acceptance.py."""
    times = [r["summary"]["total_time"] for r in runs
             if r["status"] == "done" and r["summary"] and not r["summary"].get("remaining")]
    return conclude(times, len(runs), result["stuck"] if result else 0, limit,
                    active=any(r["status"] in ("queued", "running") for r in runs),
                    hotspots=(result or {}).get("hotspots") or [], pairs=(result or {}).get("pairs"), chairs=(result or {}).get("chairs"))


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
    if body.mode == "led" and not has_fallen(body.incident):
        raise HTTPException(422, "LED đổi hướng chỉ chạy trong kịch bản có vật rơi")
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

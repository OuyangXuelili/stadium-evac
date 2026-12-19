"""API mo phong so tan: uv run uvicorn api.main:app --port 8000"""
import os
import uuid
from concurrent.futures import ProcessPoolExecutor
from contextlib import asynccontextmanager
from datetime import UTC
from typing import Literal

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select, update

from evac.stand import Stand, StandSpec, build_stand
from evac.viewer import ring
from evac.zones import suggest_plan, zone_sizes

from . import jobs
from .db import DATA, Base, Run, engine, session

MAX_PEOPLE = 5000
WORKERS = int(os.environ.get("EVAC_WORKERS", "2"))


class Spec(BaseModel):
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


class Situation(BaseModel):
    spec: Spec = Spec()
    blocked: list[str] = []

    @model_validator(mode="after")
    def check_doors(self):
        doors = {str(i + 1) for i in range(self.spec.doors)}
        if unknown := set(self.blocked) - doors:
            raise ValueError(f"Không có cửa {', '.join(sorted(unknown))}")
        if not doors - set(self.blocked):
            raise ValueError("Phải còn ít nhất một cửa mở")
        self.blocked = sorted(set(self.blocked), key=int)
        return self

    def open_doors(self) -> list[str]:
        return [str(i + 1) for i in range(self.spec.doors) if str(i + 1) not in self.blocked]


class RunRequest(Situation):
    people: int | None = Field(None, ge=1)  # bo trong = kin ghe
    mode: Literal["nearest", "plan", "reroute"] = "nearest"
    plan: dict[str, str] | None = None  # bo trong khi mode = plan: dung de xuat cua he thong
    seed: int = Field(1, ge=0, le=2**31)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    with session() as s:  # may chu tat giua chung thi cac luot nay khong con ai chay
        s.execute(update(Run).where(Run.status.in_(["queued", "running"]))
                  .values(status="failed", error="Máy chủ khởi động lại khi đang chạy"))
        s.commit()
    app.state.pool = ProcessPoolExecutor(WORKERS, initializer=jobs.start_worker)
    yield
    app.state.pool.shutdown(wait=False, cancel_futures=True)


app = FastAPI(title="Mô phỏng sơ tán khán đài", lifespan=lifespan)


def view(run: Run) -> dict:
    data = {c.name: getattr(run, c.name) for c in Run.__table__.columns}
    if run.created.tzinfo is None:  # SQLite khong giu mui gio
        data["created"] = run.created.replace(tzinfo=UTC)
    return data


def find(run_id: str) -> Run:
    with session() as s:
        if run := s.get(Run, run_id):
            return run
    raise HTTPException(404, "Không có lượt chạy này")


@app.post("/api/layout")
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


@app.post("/api/runs", status_code=202)
def create_run(body: RunRequest) -> dict:
    stand = body.spec.build()
    seats = len(stand.seats)
    if body.people and body.people > seats:
        raise HTTPException(422, f"Khán đài chỉ có {seats} chỗ")
    request = body.model_dump()
    if body.mode != "plan":
        request["plan"] = None
    else:
        plan = body.plan or suggest_plan(stand, body.open_doors())
        if wrong := set(plan) - set(zone_sizes(stand)):
            raise HTTPException(422, f"Không có khu {', '.join(sorted(wrong))}")
        if wrong := set(plan.values()) - set(body.open_doors()):
            raise HTTPException(422, f"Phiếu dùng cửa không mở: {', '.join(sorted(wrong))}")
        request["plan"] = plan
    people = body.people or seats
    run = Run(id=uuid.uuid4().hex, request=request, people=people, remaining=people)
    with session() as s:
        s.add(run)
        s.commit()
        out = view(run)
    app.state.pool.submit(jobs.execute, out["id"], request)
    return out


@app.get("/api/runs")
def list_runs(limit: int = 50) -> list[dict]:
    with session() as s:
        return [view(r) for r in s.scalars(select(Run).order_by(Run.created.desc()).limit(min(limit, 200)))]


@app.get("/api/runs/{run_id}")
def get_run(run_id: str) -> dict:
    return view(find(run_id))


@app.get("/api/runs/{run_id}/frames")
def get_frames(run_id: str) -> Response:
    if find(run_id).status != "done":
        raise HTTPException(409, "Lượt này chưa chạy xong")
    data = (DATA / f"{run_id}.frames.json.gz").read_bytes()
    return Response(data, media_type="application/json", headers={"Content-Encoding": "gzip"})

"""Mọi địa chỉ của web. Mỗi hàm chỉ kiểm dữ liệu nhận vào rồi gọi một nghiệp vụ trong services/workflow.py.

Nhận: yêu cầu HTTP kèm phiên đăng nhập. Trả: JSON, CSV, hoặc lỗi có câu báo cho người dùng."""
import os
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, Json, ValidationError
from sqlalchemy import delete

from api import feeds, intakes
from services import auth
from services.simulation import AnySpec, Situation, import_drawing, layout, stand_of, stats as stats
from services.workflow import Name, Reading, Report, RunInput, ScenarioInput, TierInput, Workflow
from services import headcount as counting
from services import dataset, queue
from db import LoginSession, Option, Run, StandVersion, Venue, migrate, session


@asynccontextmanager
async def lifespan(app: FastAPI):
    migrate()
    with session() as s:
        dataset.prepare(s)
        s.commit()
    # EVAC_WORKERS=0: web không tự chạy mô phỏng, để worker.py lo
    runner = None if os.getenv("EVAC_WORKERS") == "0" else queue.Runner()
    if runner:
        runner.start()
    try:
        yield
    finally:
        if runner:
            runner.stop()


app = FastAPI(title="Mô phỏng sơ tán khán đài", lifespan=lifespan)
api = APIRouter(prefix="/api/v1")


@app.exception_handler(HTTPException)
async def error(request, exc):
    return JSONResponse({"code": exc.status_code, "detail": exc.detail, "field": None}, exc.status_code)


@app.exception_handler(RequestValidationError)
@app.exception_handler(ValidationError)
async def invalid(request, exc):
    issue = exc.errors()[0]
    message = issue["msg"].removeprefix("Value error, ") if issue["type"] == "value_error" else "Kiểm tra lại dữ liệu đã nhập"
    return JSONResponse({"code": 422, "detail": message, "field": ".".join(map(str, issue["loc"]))}, 422)


def workflow(request: Request):
    with session() as s:
        token = request.cookies.get("session", "")
        csrf = None if request.method == "GET" else request.headers.get("x-csrf-token", "")
        actor = auth.authenticate(s, token, csrf)
        yield Workflow(s, actor, request.headers.get("x-stand"))
        s.commit()


Service = Annotated[Workflow, Depends(workflow, scope="function")]


def profile(actor, token):
    return {"member_id": actor.id, "id": actor.user_id, "role": actor.role, "csrf": auth.csrf(token)}


@api.post("/auth/login")
def login(body: auth.Credentials, request: Request, response: Response):
    # Trình duyệt phải gửi yêu cầu cùng nguồn để đặt được tiêu đề này.
    if request.headers.get("x-csrf-token") != "login":
        raise HTTPException(403, "Hãy đăng nhập từ trang của sân")
    with session() as s:
        token, actor = auth.login(s, body, request.client.host if request.client else "")
        secure = request.url.hostname not in {"localhost", "127.0.0.1", "::1"}
        response.set_cookie("session", token, httponly=True, samesite="lax", secure=secure, max_age=auth.TTL)
        return profile(actor, token)


@api.get("/auth/me")
def me(w: Service, request: Request):
    return profile(w.actor, request.cookies["session"])


@api.post("/auth/logout")
def logout(w: Service, request: Request, response: Response):
    w.s.execute(delete(LoginSession).where(LoginSession.id == auth.digest(request.cookies["session"])))
    response.delete_cookie("session")
    return {"ok": True}


@api.get("/members")
def members(w: Service):
    return auth.members(w.s, w.actor)


@api.post("/members")
def account(w: Service, body: auth.Account):
    return auth.create_account(w.s, w.actor, body)


@api.patch("/members/{key}")
def change_role(w: Service, key: str, body: auth.RoleChange):
    return auth.change_role(w.s, w.actor, key, body.role)


@api.post("/layout")
def preview(w: Service, body: Situation):
    return layout(body)


MAX_FILE = 50 * 1024 * 1024


@api.post("/drawings")
def drawing(w: Service, file: Annotated[UploadFile, File()],
            mapping: Annotated[Json[dict[str, str | None]] | None, Form()] = None,
            unit: Annotated[str | None, Form()] = None):
    auth.require(w.actor, "engineer")
    data = file.file.read(MAX_FILE + 1)
    if len(data) > MAX_FILE:
        raise HTTPException(413, "Bản vẽ lớn hơn 50 MB")
    return import_drawing(file.filename or "", data, mapping, unit)


@api.get("/product/tier")
def tier(w: Service):
    return w.tier()


@api.get("/product")
def product(w: Service):
    return w.product()


@api.get("/headcounts")
def headcounts(w: Service):
    return w.headcounts()


HeadcountName = Annotated[str, Form(min_length=1, max_length=120)]


@api.post("/headcounts")
def create_headcount(w: Service, name: HeadcountName, source: Annotated[Literal["full", "files", "sample", "mix"], Form()],
                     tickets: Annotated[UploadFile | None, File()] = None,
                     gate: Annotated[UploadFile | None, File()] = None,
                     camera: Annotated[UploadFile | None, File()] = None,
                     events: Annotated[UploadFile | None, File()] = None,
                     groups: Annotated[Json[dict[str, int]] | None, Form()] = None, fill: Annotated[bool, Form()] = False):
    """source=mix: groups là số người từng nhóm, fill=true thì ghế còn lại chia theo tỷ lệ nhóm tuổi."""
    auth.require(w.actor, "engineer")
    if source == "mix" and not groups:
        raise HTTPException(422, "Cần số người từng nhóm")
    files = None
    if source == "sample":
        files = sample_files(w)
    elif source == "files":
        if not tickets:
            raise HTTPException(422, "Cần file vé")
        files = uploaded(tickets, gate, camera, events)
    return w.create_headcount(name.strip(), source, files, groups, fill)


def uploaded(tickets, gate, camera, events):
    return {k: f.file.read(counting.MAX_CSV + 1) for k, f in
            (("tickets", tickets), ("gate", gate), ("camera", camera), ("events", events)) if f}


@api.post("/headcounts/check")
def check_files(w: Service, tickets: Annotated[UploadFile, File()], gate: Annotated[UploadFile | None, File()] = None,
                camera: Annotated[UploadFile | None, File()] = None, events: Annotated[UploadFile | None, File()] = None):
    return w.check_files(uploaded(tickets, gate, camera, events))


def sample_files(w, wrong_camera=False):
    version = w.product_stand()[1]
    return counting.sample(stand_of(version.spec), wrong_camera, dataset.classes(w.s, version.id))


@api.get("/headcounts/sample/{kind}.csv")
def sample_file(w: Service, kind: Literal["tickets", "gate", "camera", "camera-wrong", "events"]):
    data = sample_files(w, kind == "camera-wrong")[kind.split("-")[0]]
    name = {"tickets": "ve", "gate": "quet-cong", "camera": "camera", "camera-wrong": "camera-lech-10", "events": "su-kien"}[kind]
    return Response(data, media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{name}.csv"'})


Clock = Annotated[str, Field(pattern=r"^([0-3]\d|4[0-7]):[0-5]\d$")]  # 24:05 là 0 giờ 5 phút đêm hôm sau


class Moment(BaseModel):
    at: Clock
    name: str = Field(min_length=1, max_length=120)


@api.get("/headcounts/{key}/at/{at}")
def count_at(w: Service, key: str, at: Clock):
    return w.count_at(key, counting.minute(at))


@api.post("/headcounts/{key}/snapshot")
def snapshot(w: Service, key: str, body: Moment):
    return w.snapshot(key, counting.minute(body.at), body.name.strip())


class Choice(BaseModel):
    source: Literal["tickets", "camera"]
    reason: str = Field(min_length=3, max_length=500)


@api.post("/headcounts/{key}/choose")
def choose(w: Service, key: str, body: Choice):
    return w.choose(key, body.source, body.reason.strip())


@api.get("/scenarios")
def scenarios(w: Service):
    return w.scenarios()


@api.get("/venues")
def venues(w: Service):
    return w.venues()


@api.post("/venues")
def create_venue(w: Service, body: Name):
    return w.add(Venue, name=body.name)


@api.get("/venues/{key}")
def venue(w: Service, key: str):
    return w.venue(key)


@api.get("/venues/{key}/stands")
def stands(w: Service, key: str):
    return w.venue(key)["stands"]


@api.post("/venues/{key}/stands")
def create_stand(w: Service, key: str, body: Name):
    return w.create_stand(key, body.name)


@api.get("/stands/{key}")
def stand(w: Service, key: str):
    return w.stand(key)


@api.post("/stands/{key}/versions")
def version(w: Service, key: str, body: AnySpec):
    return w.version(key, body)


@api.get("/stand-versions/{key}")
def read_version(w: Service, key: str):
    return w.find(StandVersion, key)


@api.patch("/stand-versions/{key}")
def edit(w: Service, key: str, body: AnySpec):
    return w.edit_version(key, body)


@api.post("/stand-versions/{key}/confirm")
def confirm(w: Service, key: str):
    return w.edit_version(key, None)


@api.post("/stand-versions/{key}/scenarios")
def scenario(w: Service, key: str, body: ScenarioInput):
    return w.create_scenario(key, body)


@api.get("/scenarios/{key}")
def get_scenario(w: Service, key: str):
    return w.scenario_page(key)


@api.get("/scenarios/{key}/before-fire")
def before_fire(w: Service, key: str):
    """Phương án khán giả tự đi của đúng tình huống đó nhưng không có cháy. null nếu chưa chạy."""
    return w.before_fire(key)


@api.get("/scenarios/{key}/engine-input")
def engine_input(w: Service, key: str, order: str | None = None, head_start: float | None = None):
    """Đúng gói dữ liệu engine sẽ nhận, để đối chiếu hoặc chạy bằng engine khác. order: thứ tự ưu tiên, dấu / là cùng đợt, dấu phẩy là đợt sau.
    Ví dụ order=nguy_hiem/khuyet_tat,vip&head_start=30"""
    auth.require(w.actor, "engineer")
    packed = w.engine_input(key, levels(order, head_start))
    return packed.model_dump() | {"sha256": packed.fingerprint()}


def levels(order: str | None, head_start: float | None):
    return {"order": [level.split("/") for level in order.split(",")], "head_start": head_start} if order else None


@api.get("/scenarios/{key}/guests.csv")
def guests_csv(w: Service, key: str, order: str | None = None, head_start: float | None = None):
    """Danh sách khách lúc sự cố kèm mức ra và lối đề xuất. order viết như ở engine-input."""
    return Response(w.guests_csv(key, levels(order, head_start)), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="danh-sach-khach.csv"'})


@api.post("/scenarios/{key}/runs", status_code=202)
def run(w: Service, key: str, body: RunInput):
    return w.run(key, body)


@api.get("/queue")
def queue_state(w: Service):
    return queue.state(w.s, w.org)


@api.post("/options/{key}/retry", status_code=202)
def retry(w: Service, key: str):
    w.retry(key)
    return w.describe(w.find(Option, key))


@api.post("/options/{key}/extend", status_code=202)
def extend(w: Service, key: str):
    w.extend(key)
    return w.describe(w.find(Option, key))


@api.get("/options/{key}/support")
def support(w: Service, key: str):
    return w.support(key)


@api.get("/scenarios/{key}/comparison")
def comparison(w: Service, key: str):
    return w.options(key)


@api.post("/scenarios/{key}/live")
def receive(w: Service, key: str, body: Reading):
    return w.receive(key, body)


@api.get("/scenarios/{key}/live")
def live(w: Service, key: str):
    return w.live(key)


@api.post("/scenarios/{key}/leds")
def propose_leds(w: Service, key: str, body: Report):
    return w.led_propose(key, body)


@api.post("/scenarios/{key}/leds/confirm")
def confirm_leds(w: Service, key: str):
    return w.led_confirm(key)


@api.get("/scenarios/{key}/leds")
def led_order(w: Service, key: str):
    return w.led_order(key)


@api.get("/approvals")
def approvals(w: Service):
    return w.options(sheets=True)


@api.get("/options/{key}")
def option(w: Service, key: str):
    return w.describe(w.find(Option, key))


@api.get("/options/{key}/runs.csv")
def runs_csv(w: Service, key: str):
    return Response(w.runs_csv(key), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="ket-qua-tung-luot.csv"'})


@api.post("/options/{key}/cancel")
def cancel(w: Service, key: str):
    return w.cancel(key)


@api.post("/options/{key}/submit")
def send_sheet(w: Service, key: str):
    return w.transition(key, "submit")


@api.post("/options/{key}/approve")
def approve(w: Service, key: str):
    return w.transition(key, "approve")


class Rejection(BaseModel):
    reason: str = Field(max_length=500)


@api.post("/options/{key}/reject")
def reject(w: Service, key: str, body: Rejection):
    return w.transition(key, "reject", body.reason.strip())


@api.get("/product/tier/options")
def tier_options(w: Service):
    """Các phương án chạy chung cả tầng."""
    return w.tier_options()


@api.post("/product/tier/options", status_code=202)
def run_tier(w: Service, body: TierInput):
    return w.run_tier(body)


@api.post("/product/tier/options/{key}/cancel")
def cancel_tier(w: Service, key: str):
    return w.cancel_tier(key)


@api.get("/runs/{key}")
def get_run(w: Service, key: str):
    return w.get_run(key)


@api.get("/runs/{key}/frames")
def frames(w: Service, key: str):
    return Response(w.frames(key), media_type="application/json", headers={"Content-Encoding": "gzip"})


api.include_router(feeds.router(Service))
api.include_router(intakes.router(Service))
app.include_router(api)

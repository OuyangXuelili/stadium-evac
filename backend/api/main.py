import os
from concurrent.futures import ProcessPoolExecutor
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, Json, ValidationError
from sqlalchemy import delete, update

from services import auth
from services.simulation import AnySpec, Situation, import_drawing, layout, stats as stats
from services.workflow import Name, RunInput, ScenarioInput, Workflow, check
from services import jobs
from db import DATA, LoginSession, Option, Run, StandVersion, Venue, migrate, session


@asynccontextmanager
async def lifespan(app: FastAPI):
    migrate()
    with session() as s:
        s.execute(update(Run).where(Run.status.in_(["queued", "running"]))
                  .values(status="failed", error="Máy chủ khởi động lại khi đang chạy"))
        s.commit()
    app.state.pool = ProcessPoolExecutor(int(os.getenv("EVAC_WORKERS", "2")), initializer=jobs.start_worker)
    try:
        yield
    finally:
        app.state.pool.shutdown(wait=False, cancel_futures=True)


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
        yield Workflow(s, actor)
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


@api.get("/overview")
def overview(w: Service):
    return w.overview()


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
    return w.scenario(key)


@api.post("/scenarios/{key}/runs", status_code=202)
def run(w: Service, key: str, body: RunInput):
    result = w.run(key, body)
    w.s.expire_on_commit = False
    w.s.commit()
    for item in result["runs"]:
        app.state.pool.submit(jobs.execute, w.org, item["id"], result["request"], item["seed"])
    return result


@api.get("/scenarios/{key}/comparison")
def comparison(w: Service, key: str):
    return w.options(key)


@api.get("/archive")
def archive(w: Service):
    return w.options()


@api.get("/approvals")
def approvals(w: Service):
    return w.options(sheets=True)


@api.get("/options/{key}")
def option(w: Service, key: str):
    return w.describe(w.find(Option, key))


@api.post("/options/{key}/cancel")
def cancel(w: Service, key: str):
    return w.cancel(key)


@api.post("/options/{key}/submit")
def submit(w: Service, key: str):
    return w.transition(key, "submit")


@api.post("/options/{key}/approve")
def approve(w: Service, key: str):
    return w.transition(key, "approve")


class Rejection(BaseModel):
    reason: str = Field(max_length=500)


@api.post("/options/{key}/reject")
def reject(w: Service, key: str, body: Rejection):
    return w.transition(key, "reject", body.reason.strip())


@api.get("/runs/{key}")
def get_run(w: Service, key: str):
    return w.get_run(key)


@api.get("/runs/{key}/frames")
def frames(w: Service, key: str):
    item = w.get_run(key)
    check(item.status == "done", "Lượt này chưa chạy xong")
    path = DATA / f"{item.id}.frames.json.gz"
    if not path.is_file():
        raise HTTPException(404, "Không còn bản ghi chuyển động")
    return Response(path.read_bytes(), media_type="application/json", headers={"Content-Encoding": "gzip"})


app.include_router(api)

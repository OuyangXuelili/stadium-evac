"""Ghép web: mở database, chạy hàng đợi, đổi lỗi thành câu cho người dùng, và gắn địa chỉ của từng nghiệp vụ.

Địa chỉ của nghiệp vụ nào nằm ở file routes.py trong thư mục nghiệp vụ đó."""
import os
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from accounts import routes as accounts
from agent import routes as agent
from audience import dataset, feed_routes, intake_routes, routes as audience
from db import migrate, session
from results import routes as results
from runs import queue, routes as runs
from scenarios import routes as scenarios
from stands import routes as stands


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


@app.exception_handler(HTTPException)
async def error(request, exc):
    return JSONResponse({"code": exc.status_code, "detail": exc.detail, "field": None}, exc.status_code)


@app.exception_handler(RequestValidationError)
@app.exception_handler(ValidationError)
async def invalid(request, exc):
    issue = exc.errors()[0]
    message = issue["msg"].removeprefix("Value error, ") if issue["type"] == "value_error" else "Kiểm tra lại dữ liệu đã nhập"
    return JSONResponse({"code": 422, "detail": message, "field": ".".join(map(str, issue["loc"]))}, 422)


api = APIRouter(prefix="/api/v1")
for part in (accounts, stands, audience, scenarios, runs, results, feed_routes, intake_routes, agent):
    api.include_router(part.router)
app.include_router(api)

"""API nhận dữ liệu trận đấu. Người dùng mở đợt nhận trên web; máy quét, camera và hệ thống vé gửi bằng khóa riêng."""
from typing import Annotated, Generic, Literal, TypeVar

from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel, Field

from db import session
from services import feed as feeds

T = TypeVar("T")


class Rows(BaseModel, Generic[T]):
    rows: Annotated[list[T], Field(min_length=1, max_length=feeds.BATCH)]


class Named(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=120, pattern=r"\S")]


def device(kind: str):
    def check(key: str, x_device_key: Annotated[str, Header(max_length=100)] = ""):
        with session() as s:
            yield s, feeds.device(s, key, kind, x_device_key)
            s.commit()
    return Depends(check, scope="function")


def router(Service) -> APIRouter:
    api = APIRouter(prefix="/feeds", tags=["Nhận dữ liệu trận đấu"])

    @api.get("")
    def every(w: Service):
        return feeds.feeds(w)

    @api.post("")
    def open_feed(w: Service, body: Named):
        """Mở một đợt nhận. Trả về bốn khóa, mỗi nguồn một khóa, chỉ hiện lần này."""
        return feeds.open_feed(w, body.name.strip())

    @api.get("/{key}")
    def status(w: Service, key: str):
        return feeds.status(w, key)

    @api.post("/{key}/keys/{kind}")
    def replace_key(w: Service, key: str, kind: Literal["tickets", "gate", "camera", "events"]):
        """Đổi khóa của một nguồn khi khóa bị lộ."""
        return feeds.replace_key(w, key, kind)

    @api.post("/{key}/headcounts")
    def settle(w: Service, key: str, body: Named):
        """Chốt số người từ dữ liệu đã nhận tới lúc này."""
        return feeds.settle(w, key, body.name.strip())

    @api.post("/{key}/close")
    def close(w: Service, key: str):
        return feeds.close(w, key)

    @api.post("/{key}/tickets")
    def tickets(body: Rows[feeds.TicketRow], to=device("tickets")):
        return feeds.receive(*to, "tickets", body.rows)

    @api.post("/{key}/gate")
    def gate(body: Rows[feeds.GateRow], to=device("gate")):
        return feeds.receive(*to, "gate", body.rows)

    @api.post("/{key}/camera")
    def camera(body: Rows[feeds.CameraRow], to=device("camera")):
        return feeds.receive(*to, "camera", body.rows)

    @api.post("/{key}/events")
    def events(body: Rows[feeds.EventRow], to=device("events")):
        return feeds.receive(*to, "events", body.rows)

    return api

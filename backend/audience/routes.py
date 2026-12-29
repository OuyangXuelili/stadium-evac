"""Chốt số người: từ file, từ một thời điểm, hoặc kín ghế. Mỗi hàm chỉ kiểm dữ liệu nhận vào rồi gọi nghiệp vụ."""
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field, Json

from accounts import auth
from api.deps import Service
from stands.spec import stand_of

from . import dataset, headcount as counting

router = APIRouter()


@router.get("/headcounts")
def headcounts(w: Service):
    return w.headcounts()


HeadcountName = Annotated[str, Form(min_length=1, max_length=120)]


@router.post("/headcounts")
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


@router.post("/headcounts/check")
def check_files(w: Service, tickets: Annotated[UploadFile, File()], gate: Annotated[UploadFile | None, File()] = None,
                camera: Annotated[UploadFile | None, File()] = None, events: Annotated[UploadFile | None, File()] = None):
    return w.check_files(uploaded(tickets, gate, camera, events))


def sample_files(w, wrong_camera=False):
    version = w.product_stand()[1]
    return counting.sample(stand_of(version.spec), wrong_camera, dataset.classes(w.s, version.id))


@router.get("/headcounts/sample/{kind}.csv")
def sample_file(w: Service, kind: Literal["tickets", "gate", "camera", "camera-wrong", "events"]):
    data = sample_files(w, kind == "camera-wrong")[kind.split("-")[0]]
    name = {"tickets": "ve", "gate": "quet-cong", "camera": "camera", "camera-wrong": "camera-lech-10", "events": "su-kien"}[kind]
    return Response(data, media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="{name}.csv"'})


Clock = Annotated[str, Field(pattern=r"^([0-3]\d|4[0-7]):[0-5]\d$")]  # 24:05 là 0 giờ 5 phút đêm hôm sau


class Moment(BaseModel):
    at: Clock
    name: str = Field(min_length=1, max_length=120)


@router.get("/headcounts/{key}/at/{at}")
def count_at(w: Service, key: str, at: Clock):
    return w.count_at(key, counting.minute(at))


@router.post("/headcounts/{key}/snapshot")
def snapshot(w: Service, key: str, body: Moment):
    return w.snapshot(key, counting.minute(body.at), body.name.strip())


class Choice(BaseModel):
    source: Literal["tickets", "camera"]
    reason: str = Field(min_length=3, max_length=500)


@router.post("/headcounts/{key}/choose")
def choose(w: Service, key: str, body: Choice):
    return w.choose(key, body.source, body.reason.strip())

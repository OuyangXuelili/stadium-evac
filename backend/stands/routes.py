"""Sân, khu khán đài, bản vẽ và các bản mặt bằng. Mỗi hàm chỉ kiểm dữ liệu nhận vào rồi gọi nghiệp vụ."""
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import Json

from accounts import auth
from accounts.access import Name
from api.deps import Service
from db import StandVersion, Venue

from .layout import layout
from .spec import AnySpec, Situation, import_drawing

router = APIRouter()


@router.post("/layout")
def preview(w: Service, body: Situation):
    return layout(body)


MAX_FILE = 50 * 1024 * 1024


@router.post("/drawings")
def drawing(w: Service, file: Annotated[UploadFile, File()],
            mapping: Annotated[Json[dict[str, str | None]] | None, Form()] = None,
            unit: Annotated[str | None, Form()] = None):
    auth.require(w.actor, "engineer")
    data = file.file.read(MAX_FILE + 1)
    if len(data) > MAX_FILE:
        raise HTTPException(413, "Bản vẽ lớn hơn 50 MB")
    return import_drawing(file.filename or "", data, mapping, unit)


@router.get("/product/tier")
def tier(w: Service):
    return w.tier()


@router.get("/product")
def product(w: Service):
    return w.product()


@router.get("/venues")
def venues(w: Service):
    return w.venues()


@router.post("/venues")
def create_venue(w: Service, body: Name):
    return w.add(Venue, name=body.name)


@router.get("/venues/{key}")
def venue(w: Service, key: str):
    return w.venue(key)


@router.get("/venues/{key}/stands")
def stands(w: Service, key: str):
    return w.venue(key)["stands"]


@router.post("/venues/{key}/stands")
def create_stand(w: Service, key: str, body: Name):
    return w.create_stand(key, body.name)


@router.get("/stands/{key}")
def stand(w: Service, key: str):
    return w.stand(key)


@router.post("/stands/{key}/versions")
def version(w: Service, key: str, body: AnySpec):
    return w.version(key, body)


@router.get("/stand-versions/{key}")
def read_version(w: Service, key: str):
    return w.find(StandVersion, key)


@router.patch("/stand-versions/{key}")
def edit(w: Service, key: str, body: AnySpec):
    return w.edit_version(key, body)


@router.post("/stand-versions/{key}/confirm")
def confirm(w: Service, key: str):
    return w.edit_version(key, None)

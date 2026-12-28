"""Nền chung của mọi nghiệp vụ: chỉ đọc và ghi dữ liệu trong đơn vị của người đang dùng, theo đúng vai trò.

Nhận: phiên database, người dùng, khu đang xem. Trả: đối tượng tìm được, hoặc lỗi 403, 404, 409, 422 bằng câu cho người dùng đọc."""
from contextlib import contextmanager

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select

from .auth import require


class Name(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    name: str = Field(min_length=1, max_length=120)


def check(condition, message):
    if not condition:
        raise HTTPException(409, message)


@contextmanager
def readable():
    """Lỗi dữ liệu của tình huống là câu viết cho người dùng, trả về như lỗi nhập liệu."""
    try:
        yield
    except ValidationError:
        raise
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


class Access:
    def __init__(self, session, actor, stand=None):
        self.s = session
        self.actor = actor
        self.org = actor.organization_id
        self.chosen = stand  # khu khán đài người dùng đang xem, bỏ trống thì theo khu mặc định

    def query(self, model):
        return select(model).where(model.organization_id == self.org)

    def find(self, model, key):
        obj = self.s.scalar(self.query(model).where(model.id == key))
        if not obj:
            raise HTTPException(404, "Không tìm thấy dữ liệu")
        return obj

    def add(self, model, **fields):
        require(self.actor, "engineer")
        obj = model(organization_id=self.org, **fields)
        self.s.add(obj)
        self.s.flush()
        return obj

"""Phần dùng chung của mọi địa chỉ: kiểm phiên đăng nhập rồi mở nghiệp vụ cho đúng người đó."""
from typing import Annotated

from fastapi import Depends, Request

from accounts import auth
from db import session
from workflow import Workflow


def workflow(request: Request):
    with session() as s:
        token = request.cookies.get("session", "")
        csrf = None if request.method == "GET" else request.headers.get("x-csrf-token", "")
        actor = auth.authenticate(s, token, csrf)
        yield Workflow(s, actor, request.headers.get("x-stand"))
        s.commit()


Service = Annotated[Workflow, Depends(workflow, scope="function")]

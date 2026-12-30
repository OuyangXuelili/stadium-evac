"""Đăng nhập, đăng xuất và quản lý tài khoản. Mỗi hàm chỉ kiểm dữ liệu nhận vào rồi gọi nghiệp vụ."""
from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import delete

from accounts import auth
from api.deps import Service
from db import LoginSession, session

router = APIRouter()


def profile(actor, token):
    return {"member_id": actor.id, "id": actor.user_id, "role": actor.role, "csrf": auth.csrf(token)}


@router.post("/auth/login")
def login(body: auth.Credentials, request: Request, response: Response):
    # Trình duyệt phải gửi yêu cầu cùng nguồn để đặt được tiêu đề này.
    if request.headers.get("x-csrf-token") != "login":
        raise HTTPException(403, "Hãy đăng nhập từ trang của sân")
    with session() as s:
        token, actor = auth.login(s, body, request.client.host if request.client else "")
        secure = request.url.hostname not in {"localhost", "127.0.0.1", "::1"}
        response.set_cookie("session", token, httponly=True, samesite="lax", secure=secure, max_age=auth.TTL)
        return profile(actor, token)


@router.get("/auth/me")
def me(w: Service, request: Request):
    return profile(w.actor, request.cookies["session"])


@router.post("/auth/logout")
def logout(w: Service, request: Request, response: Response):
    w.s.execute(delete(LoginSession).where(LoginSession.id == auth.digest(request.cookies["session"])))
    response.delete_cookie("session")
    return {"ok": True}


@router.get("/members")
def members(w: Service):
    return auth.members(w.s, w.actor)


@router.post("/members")
def account(w: Service, body: auth.Account):
    return auth.create_account(w.s, w.actor, body)


@router.patch("/members/{key}")
def change_role(w: Service, key: str, body: auth.RoleChange):
    return auth.change_role(w.s, w.actor, key, body.role)

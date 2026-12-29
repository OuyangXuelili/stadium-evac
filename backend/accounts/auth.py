"""Tài khoản, đăng nhập, vai trò và nhật ký thao tác.

Nhận: email và mật khẩu, hoặc mã phiên. Trả: người dùng đang thao tác, hoặc lỗi 401, 403, 429. Mật khẩu và mã phiên chỉ lưu mã băm."""
import hashlib
import secrets
from threading import Lock
from time import time
from typing import Literal

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from db import AuditLog, LoginFailure, LoginSession, Member, User

hasher = PasswordHasher()
login_lock = Lock()
TTL = 12 * 3600
Role = Literal["admin", "engineer", "reviewer", "viewer"]


class Credentials(BaseModel):
    email: str = Field(max_length=254, pattern=r"^([^@\s]+@[^@\s]+\.[^@\s]+|[a-z0-9._-]{2,64})$")
    """Email hoặc tên đăng nhập ngắn (chữ thường, số, dấu . _ -)."""
    password: str = Field(min_length=1, max_length=256)

    @field_validator("email", mode="before")
    @classmethod
    def normalize(cls, value):
        return value.strip().lower() if isinstance(value, str) else value


class Account(Credentials):
    role: Role
    password: str = Field(min_length=10, max_length=256)


def require(actor, role):
    if actor.role != role:
        raise HTTPException(403, "Bạn không có quyền thực hiện thao tác này")


def audit(s, actor, action, target):
    s.add(AuditLog(organization_id=actor.organization_id, user_id=actor.user_id,
                   action=action, target=target, at=time()))


def create_account(s, actor, body: Account):
    require(actor, "admin")
    return provision(s, actor.organization_id, body)


def provision(s, org, body: Account):
    user = User(email=body.email, password_hash=hasher.hash(body.password))
    try:
        s.add(user)
        s.flush()
        s.add(Member(organization_id=org, user_id=user.id, role=body.role))
        s.commit()
    except IntegrityError:
        s.rollback()
        raise HTTPException(409, "Không thể tạo tài khoản với email này")
    return {"email": body.email, "role": body.role}


def members(s, actor):
    require(actor, "admin")
    rows = s.execute(select(Member.id, User.email, Member.role).join(Member).where(
        Member.organization_id == actor.organization_id))
    return [dict(row) for row in rows.mappings()]


class RoleChange(BaseModel):
    role: Role


def change_role(s, actor, key, role):
    member = s.scalar(select(Member).where(Member.organization_id == actor.organization_id, Member.id == key))
    if not member:
        raise HTTPException(404, "Không tìm thấy tài khoản")
    require(actor, "admin")
    if member.id == actor.id:
        raise HTTPException(403, "Không thể tự đổi vai trò")
    member.role = role
    s.execute(delete(LoginSession).where(LoginSession.member_id == key))
    audit(s, actor, "role", key)
    return {"role": role}


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def csrf(token):
    return digest("csrf:" + token)


def login(s, body: Credentials, ip):
    key = digest(body.email)
    address = digest("ip:" + ip)
    with login_lock:
        s.execute(delete(LoginFailure).where(LoginFailure.at < time() - 900))
        for bucket, limit in [(key, 5), (address, 30)]:
            if s.scalar(select(func.count()).where(LoginFailure.key == bucket)) >= limit:
                raise HTTPException(429, "Đăng nhập sai nhiều lần. Thử lại sau 15 phút.")
        row = s.execute(select(User, Member).join(Member).where(User.email == body.email)).first()
        try:
            if not row:
                hasher.hash(body.password)
                raise VerificationError()
            user, actor = row
            hasher.verify(user.password_hash, body.password)
        except VerificationError:
            for bucket in (key, address):
                s.add(LoginFailure(key=bucket, at=time()))
            if row:
                audit(s, actor, "login_failed", actor.user_id)
            s.commit()
            raise HTTPException(401, "Email hoặc mật khẩu chưa đúng")
        token = secrets.token_urlsafe(32)
        s.execute(delete(LoginFailure).where(LoginFailure.key == key))
        s.execute(delete(LoginSession).where(LoginSession.expires <= time()))
        s.add(LoginSession(id=digest(token), member_id=actor.id, expires=time() + TTL))
        audit(s, actor, "login", actor.user_id)
        s.commit()
        return token, actor


def authenticate(s, token, submitted):
    actor = s.scalar(select(Member).join(LoginSession).where(
        LoginSession.id == digest(token), LoginSession.expires > time()))
    if not actor:
        raise HTTPException(401, "Vui lòng đăng nhập lại")
    if submitted is not None and not secrets.compare_digest(csrf(token).encode(), submitted.encode()):
        raise HTTPException(403, "Yêu cầu không hợp lệ. Hãy tải lại trang.")
    return actor

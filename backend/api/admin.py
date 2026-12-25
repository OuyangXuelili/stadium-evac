"""Lệnh tạo tài khoản quản trị đầu tiên, chạy trên máy chủ. Nhận: email và mật khẩu gõ tay. Trả: tài khoản mới trong database."""
import argparse
from getpass import getpass

from pydantic import ValidationError
from sqlalchemy import select

from db import Member, migrate, session
from services.auth import Account, provision


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["create-admin"])
    parser.parse_args()
    migrate()
    with session() as s:
        if s.scalar(select(Member.id).where(Member.organization_id == "initial", Member.role == "admin")):
            parser.error("Đơn vị đã có quản trị viên")
        email = input("Email: ")
        password = getpass("Mật khẩu (ít nhất 10 ký tự): ")
        if password != getpass("Nhập lại mật khẩu: "):
            parser.error("Hai lần nhập mật khẩu khác nhau")
        try:
            account = Account(email=email, password=password, role="admin")
        except ValidationError:
            parser.error("Kiểm tra email và mật khẩu (10 đến 256 ký tự)")
        provision(s, "initial", account)
        print("Đã tạo tài khoản quản trị")


if __name__ == "__main__":
    main()

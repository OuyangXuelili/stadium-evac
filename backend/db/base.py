"""Nền chung của mọi bảng. Từng nhóm bảng nằm ở db/tables/."""
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass

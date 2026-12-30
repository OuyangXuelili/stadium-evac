"""Bảng sân, khu khán đài, các bản mặt bằng, khu và ghế."""
from uuid import uuid4

from sqlalchemy import JSON, Boolean, CheckConstraint, Float, ForeignKey, ForeignKeyConstraint, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base


class Venue(Base):
    __tablename__ = "venue"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid4().hex)
    organization_id: Mapped[str] = mapped_column(String(32), ForeignKey("organization.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))


class Stand(Base):
    __tablename__ = "stand"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid4().hex)
    organization_id: Mapped[str] = mapped_column(String(32), ForeignKey("organization.id"), index=True)
    venue_id: Mapped[str] = mapped_column(String(32), ForeignKey("venue.id"))
    name: Mapped[str] = mapped_column(String(120))
    current_id: Mapped[str | None] = mapped_column(String(32))
    facts: Mapped[dict | None] = mapped_column(JSON)  # mốc thời gian, nguồn, điều chưa chắc chắn


class StandVersion(Base):
    __tablename__ = "stand_version"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid4().hex)
    organization_id: Mapped[str] = mapped_column(String(32), ForeignKey("organization.id"), index=True)
    stand_id: Mapped[str] = mapped_column(String(32), ForeignKey("stand.id"))
    spec: Mapped[dict] = mapped_column(JSON)
    created: Mapped[float] = mapped_column(Float)
    confirmed_by: Mapped[str | None] = mapped_column(String(32), ForeignKey("user.id"))
    confirmed_at: Mapped[float | None] = mapped_column(Float)


class Area(Base):
    """Khu ghế theo loại vé của một phiên bản mặt bằng."""
    __tablename__ = "area"
    __table_args__ = (CheckConstraint("seat_class IN ('vip', 'standard', 'wheelchair')", name="ck_area_class"),
                      CheckConstraint("time_limit > 0", name="ck_area_limit"))
    version_id: Mapped[str] = mapped_column(String(32), ForeignKey("stand_version.id"), primary_key=True)
    name: Mapped[str] = mapped_column(String(60), primary_key=True)
    seat_class: Mapped[str] = mapped_column(String(10))
    doors: Mapped[list] = mapped_column(JSON)  # cửa riêng của khu; rỗng = cửa nào cũng được
    step_free: Mapped[bool] = mapped_column(Boolean)  # có lối phẳng, không bậc, ra hành lang
    time_limit: Mapped[float | None] = mapped_column(Float)  # giây tối đa theo hồ sơ thiết kế của khu; trống = mốc chung của khán đài


class Seat(Base):
    """Ghế của một phiên bản mặt bằng đã xác nhận. idx là vị trí trong spec["seats"], cũng là số ghế engine dùng."""
    __tablename__ = "seat"
    __table_args__ = (UniqueConstraint("version_id", "block", "row", "number", name="uq_seat_label"),
                      ForeignKeyConstraint(["version_id", "area"], ["area.version_id", "area.name"], name="fk_seat_area"))
    version_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    idx: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    block: Mapped[int] = mapped_column(Integer)
    row: Mapped[int] = mapped_column(Integer)
    number: Mapped[int] = mapped_column(Integer)
    x: Mapped[float] = mapped_column(Float)
    y: Mapped[float] = mapped_column(Float)
    area: Mapped[str] = mapped_column(String(60))

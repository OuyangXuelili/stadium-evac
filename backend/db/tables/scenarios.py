"""Bảng kịch bản và số camera đếm trực tiếp."""
from uuid import uuid4

from sqlalchemy import JSON, CheckConstraint, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base


class Scenario(Base):
    __tablename__ = "scenario"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid4().hex)
    organization_id: Mapped[str] = mapped_column(String(32), ForeignKey("organization.id"), index=True)
    version_id: Mapped[str] = mapped_column(String(32), ForeignKey("stand_version.id"))
    name: Mapped[str] = mapped_column(String(120))
    blocked: Mapped[list] = mapped_column(JSON)
    people: Mapped[int] = mapped_column(Integer)  # số người được mô phỏng
    headcount_id: Mapped[str | None] = mapped_column(ForeignKey("headcount.id"))
    incident: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))  # vật rơi khi cháy, xem scenarios/situation.py
    led_order: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))  # lệnh đèn LED mới nhất, kèm trạng thái đề xuất hay đã xác nhận
    narrowed: Mapped[list | None] = mapped_column(JSON(none_as_null=True))  # cửa chỉ mở một phần


class LiveCount(Base):
    """Số camera trực tiếp: đã có bao nhiêu người ra ở mỗi lối, cộng dồn từ lúc báo động."""
    __tablename__ = "live_count"
    __table_args__ = (CheckConstraint("count_out >= 0", name="ck_live_count"),)
    scenario_id: Mapped[str] = mapped_column(String(32), ForeignKey("scenario.id"), primary_key=True)
    received: Mapped[float] = mapped_column(Float, primary_key=True)
    door: Mapped[str] = mapped_column(String(8), primary_key=True)
    at: Mapped[float] = mapped_column(Float)  # giây sau hiệu lệnh
    count_out: Mapped[int] = mapped_column(Integer)

"""Bảng phương án, từng lượt chạy, tiến trình chạy và phiếu duyệt."""
from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..base import Base


class Option(Base):
    """Một phương án trong một tình huống, được chạy nhiều lượt với seed khác nhau."""
    __tablename__ = "options"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organization.id"))
    scenario_id: Mapped[str | None] = mapped_column(ForeignKey("scenario.id"))
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), index=True)
    request: Mapped[dict] = mapped_column(JSON)
    people: Mapped[int] = mapped_column(Integer)
    input_hash: Mapped[str | None] = mapped_column(String(64))  # mã băm của gói dữ liệu đã đưa cho engine
    runs: Mapped[list["Run"]] = relationship(order_by="Run.seed", lazy="selectin")


class Run(Base):
    __tablename__ = "runs"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    option_id: Mapped[str] = mapped_column(ForeignKey("options.id"), index=True)
    engine_version: Mapped[str | None] = mapped_column(String(128))
    seed: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(10), default="queued")  # queued running done failed canceled
    remaining: Mapped[int] = mapped_column(Integer)
    sim_time: Mapped[float] = mapped_column(Float, default=0.0)
    summary: Mapped[dict | None] = mapped_column(JSON, default=None)
    error: Mapped[str | None] = mapped_column(String(500), default=None)
    owner: Mapped[str | None] = mapped_column(String(32))  # tiến trình đang giữ lượt, xem runs/queue.py
    beat: Mapped[float | None] = mapped_column(Float)  # lần cuối người giữ báo còn sống
    tries: Mapped[int] = mapped_column(Integer, default=0)
    later: Mapped[bool] = mapped_column(Boolean, default=False)  # lượt chạy dài, nhường lượt người dùng vừa bấm


class Worker(Base):
    """Tiến trình chạy mô phỏng đang mở."""
    __tablename__ = "worker"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    core: Mapped[str] = mapped_column(String(128))
    slots: Mapped[int] = mapped_column(Integer)
    beat: Mapped[float] = mapped_column(Float)


class Approval(Base):
    __tablename__ = "approval"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid4().hex)
    organization_id: Mapped[str] = mapped_column(String(32), ForeignKey("organization.id"), index=True)
    option_id: Mapped[str] = mapped_column(String(32), ForeignKey("options.id"), unique=True)
    author_id: Mapped[str] = mapped_column(String(32), ForeignKey("user.id"))
    status: Mapped[str] = mapped_column(String(20))
    reviewer_id: Mapped[str | None] = mapped_column(String(32), ForeignKey("user.id"))
    reason: Mapped[str | None] = mapped_column(String(500))
    changed: Mapped[float] = mapped_column(Float)

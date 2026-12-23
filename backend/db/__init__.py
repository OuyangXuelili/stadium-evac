"""Lưu phương án và các lượt chạy. Mặc định SQLite; đặt DATABASE_URL để dùng PostgreSQL."""
import os
from uuid import uuid4
from datetime import UTC, datetime
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship

DATA = Path(os.environ.get("EVAC_DATA", Path(__file__).parent.parent / "data"))
DATA.mkdir(parents=True, exist_ok=True)
URL = os.environ.get("DATABASE_URL", f"sqlite:///{(DATA / 'evac.db').as_posix()}")
# nhiều tiến trình cùng ghi tiến độ: SQLite cần chờ nhau thay vì báo lỗi ngay
engine = create_engine(URL, connect_args={"timeout": 30} if URL.startswith("sqlite") else {})


class Base(DeclarativeBase):
    pass


class Option(Base):
    """Một phương án trong một tình huống, được chạy nhiều lượt với seed khác nhau."""
    __tablename__ = "options"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    organization_id: Mapped[str] = mapped_column(ForeignKey("organization.id"))
    scenario_id: Mapped[str | None] = mapped_column(ForeignKey("scenario.id"))
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), index=True)
    request: Mapped[dict] = mapped_column(JSON)
    people: Mapped[int] = mapped_column(Integer)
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


def session() -> Session:
    return Session(engine)


def migrate() -> None:
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    command.upgrade(config, "head")


class Organization(Base):
    __tablename__ = "organization"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid4().hex)
    name: Mapped[str] = mapped_column(String(120))
    stand_id: Mapped[str | None] = mapped_column(String(32))  # khán đài của sản phẩm


class User(Base):
    __tablename__ = "user"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid4().hex)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))


class Member(Base):
    __tablename__ = "member"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid4().hex)
    organization_id: Mapped[str] = mapped_column(String(32), ForeignKey("organization.id"), index=True)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("user.id"), unique=True)
    role: Mapped[str] = mapped_column(String(20))


class LoginSession(Base):
    __tablename__ = "login_session"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    member_id: Mapped[str] = mapped_column(String(32), ForeignKey("member.id"))
    expires: Mapped[float] = mapped_column(Float)


class LoginFailure(Base):
    __tablename__ = "login_failure"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid4().hex)
    key: Mapped[str] = mapped_column(String(64), index=True)
    at: Mapped[float] = mapped_column(Float)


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


class Scenario(Base):
    __tablename__ = "scenario"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid4().hex)
    organization_id: Mapped[str] = mapped_column(String(32), ForeignKey("organization.id"), index=True)
    version_id: Mapped[str] = mapped_column(String(32), ForeignKey("stand_version.id"))
    name: Mapped[str] = mapped_column(String(120))
    blocked: Mapped[list] = mapped_column(JSON)
    people: Mapped[int] = mapped_column(Integer)  # số người được mô phỏng
    headcount_id: Mapped[str | None] = mapped_column(ForeignKey("headcount.id"))


class Headcount(Base):
    """Một lần chốt số khán giả. Không lưu họ tên, ảnh, tên bệnh, mã vé."""
    __tablename__ = "headcount"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid4().hex)
    organization_id: Mapped[str] = mapped_column(String(32), ForeignKey("organization.id"), index=True)
    version_id: Mapped[str] = mapped_column(String(32), ForeignKey("stand_version.id"))
    author_id: Mapped[str] = mapped_column(String(32), ForeignKey("user.id"))
    name: Mapped[str] = mapped_column(String(120))
    source: Mapped[str] = mapped_column(String(10))  # full files sample
    created: Mapped[float] = mapped_column(Float)
    sold: Mapped[int | None] = mapped_column(Integer)
    scanned: Mapped[int | None] = mapped_column(Integer)
    camera: Mapped[int | None] = mapped_column(Integer)
    chosen: Mapped[str | None] = mapped_column(String(10))  # tickets, camera, full; trống = chờ người chọn
    reason: Mapped[str | None] = mapped_column(String(500))
    notes: Mapped[list] = mapped_column(JSON)
    groups: Mapped[dict | None] = mapped_column(JSON)
    people: Mapped[list] = mapped_column(JSON, deferred=True)  # chưa chốt thì là danh sách vé chờ chọn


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


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid4().hex)
    organization_id: Mapped[str] = mapped_column(String(32), ForeignKey("organization.id"), index=True)
    user_id: Mapped[str] = mapped_column(String(32), ForeignKey("user.id"))
    action: Mapped[str] = mapped_column(String(32))
    target: Mapped[str] = mapped_column(String(64))
    at: Mapped[float] = mapped_column(Float)

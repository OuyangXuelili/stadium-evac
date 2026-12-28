"""Cửa vào database: nối, mở phiên, nâng cấp cấu trúc. Từng nhóm bảng nằm ở db/tables/, dùng thì gọi từ đây.

DATABASE_URL trỏ tới PostgreSQL; không đặt thì dùng SQLite để chạy thử trên một máy."""
import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from .base import Base
from .tables.accounts import Organization, User, Member, LoginSession, LoginFailure, AuditLog
from .tables.stands import Venue, Stand, StandVersion, Area, Seat
from .tables.audience import Headcount, SourceFile, Ticket, TicketEvent, CameraCount, Audience, Feed, FeedRow, Intake, IntakeRow
from .tables.scenarios import Scenario, LiveCount
from .tables.runs import Option, Run, Worker, Approval

__all__ = ["Base", "DATA", "Path", "URL", "connect", "engine", "migrate", "session",
           "Organization", "User", "Member", "LoginSession", "LoginFailure", "AuditLog",
           "Venue", "Stand", "StandVersion", "Area", "Seat",
           "Headcount", "SourceFile", "Ticket", "TicketEvent", "CameraCount", "Audience", "Feed", "FeedRow", "Intake", "IntakeRow",
           "Scenario", "LiveCount",
           "Option", "Run", "Worker", "Approval"]

DATA = Path(os.environ.get("EVAC_DATA", Path(__file__).parent.parent / "data"))
DATA.mkdir(parents=True, exist_ok=True)


def connect(url: str):
    if url.startswith("sqlite"):
        # nhiều tiến trình cùng ghi tiến độ: SQLite cần chờ nhau thay vì báo lỗi ngay
        return create_engine(url, connect_args={"timeout": 30})
    # nhà cung cấp thường ghi postgres:// hoặc postgresql://, còn thư viện đang cài là psycopg 3
    rest = url.partition("://")[2]
    # pre_ping: database khởi động lại thì tự nối lại, không báo lỗi cho người dùng
    return create_engine(f"postgresql+psycopg://{rest}", pool_pre_ping=True)


URL = os.environ.get("DATABASE_URL") or f"sqlite:///{(DATA / 'evac.db').as_posix()}"
engine = connect(URL)


def session() -> Session:
    return Session(engine)


def migrate() -> None:
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    command.upgrade(config, "head")

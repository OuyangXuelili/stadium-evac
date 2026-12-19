"""Luu phuong an va cac luot chay. Mac dinh SQLite; dat DATABASE_URL de dung PostgreSQL."""
import os
from datetime import UTC, datetime
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship

DATA = Path(os.environ.get("EVAC_DATA", Path(__file__).parent.parent / "data"))
DATA.mkdir(parents=True, exist_ok=True)
URL = os.environ.get("DATABASE_URL", f"sqlite:///{(DATA / 'evac.db').as_posix()}")
# nhieu tien trinh cung ghi tien do: SQLite can cho nhau thay vi bao loi ngay
engine = create_engine(URL, connect_args={"timeout": 30} if URL.startswith("sqlite") else {})


class Base(DeclarativeBase):
    pass


class Option(Base):
    """Mot phuong an trong mot tinh huong, duoc chay nhieu luot voi seed khac nhau."""
    __tablename__ = "options"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), index=True)
    request: Mapped[dict] = mapped_column(JSON)
    people: Mapped[int] = mapped_column(Integer)
    runs: Mapped[list["Run"]] = relationship(order_by="Run.seed", lazy="selectin")


class Run(Base):
    __tablename__ = "runs"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    option_id: Mapped[str] = mapped_column(ForeignKey("options.id"), index=True)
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

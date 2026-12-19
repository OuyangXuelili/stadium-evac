"""Luu cac luot chay. Mac dinh SQLite; dat DATABASE_URL de dung PostgreSQL."""
import os
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import JSON, DateTime, Float, Integer, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

DATA = Path(os.environ.get("EVAC_DATA", Path(__file__).parent.parent / "data"))
DATA.mkdir(parents=True, exist_ok=True)
engine = create_engine(os.environ.get("DATABASE_URL", f"sqlite:///{(DATA / 'evac.db').as_posix()}"))


class Base(DeclarativeBase):
    pass


class Run(Base):
    __tablename__ = "runs"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    created: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    status: Mapped[str] = mapped_column(String(10), default="queued")  # queued running done failed
    request: Mapped[dict] = mapped_column(JSON)
    people: Mapped[int] = mapped_column(Integer)
    remaining: Mapped[int] = mapped_column(Integer)
    sim_time: Mapped[float] = mapped_column(Float, default=0.0)
    summary: Mapped[dict | None] = mapped_column(JSON, default=None)
    error: Mapped[str | None] = mapped_column(String(500), default=None)


def session() -> Session:
    return Session(engine)


def update(run_id: str, **values) -> None:
    with session() as s:
        run = s.get(Run, run_id)
        for key, value in values.items():
            setattr(run, key, value)
        s.commit()

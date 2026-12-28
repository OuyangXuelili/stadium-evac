"""Mọi bảng của hệ thống. DATABASE_URL trỏ tới PostgreSQL; không đặt thì dùng SQLite để chạy thử trên một máy."""
import os
from uuid import uuid4
from datetime import UTC, datetime
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import (JSON, Boolean, CheckConstraint, DateTime, Float, ForeignKey, ForeignKeyConstraint, Integer, String,
                        UniqueConstraint, create_engine)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship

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
    owner: Mapped[str | None] = mapped_column(String(32))  # tiến trình đang giữ lượt, xem services/queue.py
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
    incident: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))  # vật rơi khi cháy, xem services/situation.py
    led_order: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))  # lệnh đèn LED mới nhất, kèm trạng thái đề xuất hay đã xác nhận
    narrowed: Mapped[list | None] = mapped_column(JSON(none_as_null=True))  # cửa chỉ mở một phần


class Headcount(Base):
    """Một lần chốt số khán giả. Không lưu họ tên, ảnh, tên bệnh, mã vé."""
    __tablename__ = "headcount"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid4().hex)
    organization_id: Mapped[str] = mapped_column(String(32), ForeignKey("organization.id"), index=True)
    version_id: Mapped[str] = mapped_column(String(32), ForeignKey("stand_version.id"))
    author_id: Mapped[str] = mapped_column(String(32), ForeignKey("user.id"))
    name: Mapped[str] = mapped_column(String(120))
    source: Mapped[str] = mapped_column(String(10))  # full files sample mix events api
    created: Mapped[float] = mapped_column(Float)
    sold: Mapped[int | None] = mapped_column(Integer)
    scanned: Mapped[int | None] = mapped_column(Integer)
    camera: Mapped[int | None] = mapped_column(Integer)
    chosen: Mapped[str | None] = mapped_column(String(10))  # tickets, camera, full; trống = chờ người chọn
    reason: Mapped[str | None] = mapped_column(String(500))
    notes: Mapped[list] = mapped_column(JSON)
    groups: Mapped[dict | None] = mapped_column(JSON)
    # Danh sách lấy từ sự kiện của một lần chốt khác, tại phút thứ mấy trong ngày
    at: Mapped[int | None] = mapped_column(Integer)
    origin_id: Mapped[str | None] = mapped_column(String(32), ForeignKey(
        "headcount.id", name="fk_headcount_origin", deferrable=True, initially="DEFERRED"))
    intake_id: Mapped[str | None] = mapped_column(String(32), ForeignKey("intake.id", name="fk_headcount_intake"), index=True)
    # Bản trước lưu khán giả ở đây. Giờ chỉ để đọc lại dữ liệu cũ, xem services/dataset.py
    people: Mapped[list | None] = mapped_column(JSON(none_as_null=True), deferred=True)


class Area(Base):
    """Khu ghế theo loại vé của một phiên bản mặt bằng."""
    __tablename__ = "area"
    __table_args__ = (CheckConstraint("seat_class IN ('vip', 'thuong', 'xe_lan')", name="ck_area_class"),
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


class SourceFile(Base):
    """File đã nhập cho một lần chốt. Chỉ giữ mã băm và số dòng, không giữ nội dung."""
    __tablename__ = "source_file"
    __table_args__ = (CheckConstraint("kind IN ('tickets', 'gate', 'camera', 'events')", name="ck_source_kind"),)
    headcount_id: Mapped[str] = mapped_column(String(32), ForeignKey("headcount.id"), primary_key=True)
    kind: Mapped[str] = mapped_column(String(10), primary_key=True)
    sha256: Mapped[str] = mapped_column(String(64))
    lines: Mapped[int] = mapped_column(Integer)


class Ticket(Base):
    """Vé đã bỏ mã vé: number chỉ là số thứ tự trong lần chốt này."""
    __tablename__ = "ticket"
    __table_args__ = (
        ForeignKeyConstraint(["version_id", "seat"], ["seat.version_id", "seat.idx"], name="fk_ticket_seat"),
        ForeignKeyConstraint(["headcount_id", "mate"], ["ticket.headcount_id", "ticket.number"], name="fk_ticket_mate",
                             deferrable=True, initially="DEFERRED"),
        UniqueConstraint("headcount_id", "seat", name="uq_ticket_seat"),
        CheckConstraint("mate <> number", name="ck_ticket_mate"))
    headcount_id: Mapped[str] = mapped_column(String(32), ForeignKey("headcount.id"), primary_key=True)
    number: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    version_id: Mapped[str] = mapped_column(String(32))
    seat: Mapped[int] = mapped_column(Integer)
    person_group: Mapped[str] = mapped_column(String(12))
    mate: Mapped[int | None] = mapped_column(Integer)
    scanned: Mapped[bool] = mapped_column(Boolean)  # không có file quét cổng thì coi như đã vào
    gate: Mapped[str | None] = mapped_column(String(20))


class TicketEvent(Base):
    """Việc xảy ra với một vé và giờ xảy ra. quet_mat chỉ ghi là đã qua máy, không lưu ảnh hay dữ liệu khuôn mặt."""
    __tablename__ = "ticket_event"
    __table_args__ = (
        ForeignKeyConstraint(["headcount_id", "number"], ["ticket.headcount_id", "ticket.number"], name="fk_event_ticket"),
        CheckConstraint("kind IN ('quet_ve', 'quet_mat', 'vao_ghe', 'roi_ghe')", name="ck_event_kind"),
        CheckConstraint("at >= 0 AND at < 2880", name="ck_event_at"))
    headcount_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    number: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    at: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)  # phút tính từ 0 giờ ngày diễn ra trận; quá nửa đêm thì từ 1440
    kind: Mapped[str] = mapped_column(String(10), primary_key=True)


class Feed(Base):
    """Một đợt nhận dữ liệu qua API, thường là một trận. keys: mã băm khóa của từng nguồn. salt: để băm mã vé."""
    __tablename__ = "feed"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid4().hex)
    organization_id: Mapped[str] = mapped_column(String(32), ForeignKey("organization.id"), index=True)
    version_id: Mapped[str] = mapped_column(String(32), ForeignKey("stand_version.id"))
    author_id: Mapped[str] = mapped_column(String(32), ForeignKey("user.id"))
    name: Mapped[str] = mapped_column(String(120))
    opened: Mapped[float] = mapped_column(Float)
    closed: Mapped[float | None] = mapped_column(Float)
    salt: Mapped[str] = mapped_column(String(64))
    keys: Mapped[dict] = mapped_column(JSON)


class FeedRow(Base):
    """Một dòng nhận qua API, mã vé đã băm. key là các cột không được trùng, nên gửi lại cũng chỉ có một dòng."""
    __tablename__ = "feed_row"
    __table_args__ = (CheckConstraint("kind IN ('tickets', 'gate', 'camera', 'events')", name="ck_feed_kind"),)
    feed_id: Mapped[str] = mapped_column(String(32), ForeignKey("feed.id"), primary_key=True)
    kind: Mapped[str] = mapped_column(String(10), primary_key=True)
    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    ref: Mapped[str] = mapped_column(String(32))  # lượt gửi nào đã ghi dòng này
    body: Mapped[dict] = mapped_column(JSON)
    received: Mapped[float] = mapped_column(Float)
    position: Mapped[int] = mapped_column(Integer)


class Intake(Base):
    """Một đợt nhận cho cả trận, gồm mọi khu. Xem services/intake.py. salt: để băm mã vé."""
    __tablename__ = "intake"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: uuid4().hex)
    organization_id: Mapped[str] = mapped_column(String(32), ForeignKey("organization.id"), index=True)
    author_id: Mapped[str] = mapped_column(String(32), ForeignKey("user.id"))
    name: Mapped[str] = mapped_column(String(100))
    day: Mapped[str] = mapped_column(String(10))  # ngày diễn ra trận, 2026-12-24
    areas: Mapped[list] = mapped_column(JSON)  # [{"code": "A", "version_id": ..., "shift": 0}], khối của khu cộng thêm shift
    opened: Mapped[float] = mapped_column(Float)
    closed: Mapped[float | None] = mapped_column(Float)
    touched: Mapped[float | None] = mapped_column(Float)  # lần cuối nhận dữ liệu
    salt: Mapped[str] = mapped_column(String(64))
    write_key: Mapped[str] = mapped_column(String(64))  # mã băm
    read_key: Mapped[str] = mapped_column(String(64))


class IntakeRow(Base):
    """Bản mới nhất của mỗi vé, mỗi sự kiện, mỗi khoảng đếm. Mã vé đã băm."""
    __tablename__ = "intake_row"
    __table_args__ = (CheckConstraint("kind IN ('ve', 'su_kien', 'camera')", name="ck_intake_kind"),)
    intake_id: Mapped[str] = mapped_column(String(32), ForeignKey("intake.id"), primary_key=True)
    kind: Mapped[str] = mapped_column(String(10), primary_key=True)
    key: Mapped[str] = mapped_column(String(200), primary_key=True)
    body: Mapped[dict] = mapped_column(JSON)
    updated: Mapped[float] = mapped_column(Float)  # cap_nhat của nơi gửi, không có thì lấy lúc nhận


class CameraCount(Base):
    __tablename__ = "camera_count"
    __table_args__ = (CheckConstraint("count_in >= 0 AND count_out >= 0", name="ck_camera_count"),)
    headcount_id: Mapped[str] = mapped_column(String(32), ForeignKey("headcount.id"), primary_key=True)
    at: Mapped[str] = mapped_column(String(5), primary_key=True)
    door: Mapped[str] = mapped_column(String(8), primary_key=True)
    count_in: Mapped[int] = mapped_column(Integer)
    count_out: Mapped[int] = mapped_column(Integer)


class Audience(Base):
    """Khán giả đã chốt, mỗi ghế một người. Đây là nguồn duy nhất để dựng dữ liệu cho engine."""
    __tablename__ = "audience"
    __table_args__ = (
        ForeignKeyConstraint(["version_id", "seat"], ["seat.version_id", "seat.idx"], name="fk_audience_seat"),
        ForeignKeyConstraint(["headcount_id", "mate"], ["audience.headcount_id", "audience.seat"], name="fk_audience_mate",
                             deferrable=True, initially="DEFERRED"),
        CheckConstraint("mate <> seat", name="ck_audience_mate"),
        CheckConstraint("person_group IN ('adult', 'young', 'older', 'child', 'assisted', 'wheelchair')",
                        name="ck_audience_group"),
        CheckConstraint("origin IN ('ticket', 'camera', 'share', 'old')", name="ck_audience_origin"))
    headcount_id: Mapped[str] = mapped_column(String(32), ForeignKey("headcount.id"), primary_key=True)
    seat: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    version_id: Mapped[str] = mapped_column(String(32))
    person_group: Mapped[str] = mapped_column(String(12))
    mate: Mapped[int | None] = mapped_column(Integer)  # ghế của người đi cùng
    # ticket: từ vé; camera: thêm cho khớp số camera; share: chia theo tỷ lệ; old: chép từ bản trước
    origin: Mapped[str] = mapped_column(String(10))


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


class LiveCount(Base):
    """Số camera trực tiếp: đã có bao nhiêu người ra ở mỗi lối, cộng dồn từ lúc báo động."""
    __tablename__ = "live_count"
    __table_args__ = (CheckConstraint("count_out >= 0", name="ck_live_count"),)
    scenario_id: Mapped[str] = mapped_column(String(32), ForeignKey("scenario.id"), primary_key=True)
    received: Mapped[float] = mapped_column(Float, primary_key=True)
    door: Mapped[str] = mapped_column(String(8), primary_key=True)
    at: Mapped[float] = mapped_column(Float)  # giây sau hiệu lệnh
    count_out: Mapped[int] = mapped_column(Integer)

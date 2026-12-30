"""Bảng số khán giả đã chốt, và dữ liệu vé, cổng, camera dùng để chốt."""
from uuid import uuid4

from sqlalchemy import JSON, Boolean, CheckConstraint, Float, ForeignKey, ForeignKeyConstraint, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base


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
    # Bản trước lưu khán giả ở đây. Giờ chỉ để đọc lại dữ liệu cũ, xem audience/dataset.py
    people: Mapped[list | None] = mapped_column(JSON(none_as_null=True), deferred=True)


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
    """Việc xảy ra với một vé và giờ xảy ra. face_scan chỉ ghi là đã qua máy, không lưu ảnh hay dữ liệu khuôn mặt."""
    __tablename__ = "ticket_event"
    __table_args__ = (
        ForeignKeyConstraint(["headcount_id", "number"], ["ticket.headcount_id", "ticket.number"], name="fk_event_ticket"),
        CheckConstraint("kind IN ('ticket_scan', 'face_scan', 'seat_enter', 'seat_leave')", name="ck_event_kind"),
        CheckConstraint("at >= 0 AND at < 2880", name="ck_event_at"))
    headcount_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    number: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    at: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)  # phút tính từ 0 giờ ngày diễn ra trận; quá nửa đêm thì từ 1440
    kind: Mapped[str] = mapped_column(String(12), primary_key=True)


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
    """Một đợt nhận cho cả trận, gồm mọi khu. Xem audience/intake.py. salt: để băm mã vé."""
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
    __table_args__ = (CheckConstraint("kind IN ('tickets', 'events', 'camera')", name="ck_intake_kind"),)
    intake_id: Mapped[str] = mapped_column(String(32), ForeignKey("intake.id"), primary_key=True)
    kind: Mapped[str] = mapped_column(String(10), primary_key=True)
    key: Mapped[str] = mapped_column(String(200), primary_key=True)
    body: Mapped[dict] = mapped_column(JSON)
    updated: Mapped[float] = mapped_column(Float)  # updated_at của nơi gửi, không có thì lấy lúc nhận

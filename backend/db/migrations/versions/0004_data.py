"""Ghế, vé, số camera và khán giả thành bảng riêng, thay cho một ô JSON."""
from alembic import op
from sqlalchemy import (JSON, Boolean, CheckConstraint, Column, Float, ForeignKey, ForeignKeyConstraint, Integer,
                        String, UniqueConstraint)

revision = "0004_data"
down_revision = "0003"


def upgrade():
    op.create_table(
        "area",
        Column("version_id", String(32), ForeignKey("stand_version.id"), primary_key=True),
        Column("name", String(60), primary_key=True),
        Column("seat_class", String(10), nullable=False),
        Column("doors", JSON, nullable=False),
        Column("step_free", Boolean, nullable=False),
        Column("time_limit", Float),
        CheckConstraint("time_limit > 0", name="ck_area_limit"),
        CheckConstraint("seat_class IN ('vip', 'thuong', 'xe_lan')", name="ck_area_class"),
    )
    op.create_table(
        "seat",
        Column("version_id", String(32), primary_key=True),
        Column("idx", Integer, primary_key=True, autoincrement=False),
        Column("block", Integer, nullable=False),
        Column("row", Integer, nullable=False),
        Column("number", Integer, nullable=False),
        Column("x", Float, nullable=False),
        Column("y", Float, nullable=False),
        Column("area", String(60), nullable=False),
        ForeignKeyConstraint(["version_id", "area"], ["area.version_id", "area.name"], name="fk_seat_area"),
        UniqueConstraint("version_id", "block", "row", "number", name="uq_seat_label"),
    )
    op.create_table(
        "source_file",
        Column("headcount_id", String(32), ForeignKey("headcount.id"), primary_key=True),
        Column("kind", String(10), primary_key=True),
        Column("sha256", String(64), nullable=False),
        Column("lines", Integer, nullable=False),
        CheckConstraint("kind IN ('tickets', 'gate', 'camera')", name="ck_source_kind"),
    )
    op.create_table(
        "ticket",
        Column("headcount_id", String(32), ForeignKey("headcount.id"), primary_key=True),
        Column("number", Integer, primary_key=True, autoincrement=False),
        Column("version_id", String(32), nullable=False),
        Column("seat", Integer, nullable=False),
        Column("person_group", String(12), nullable=False),
        Column("mate", Integer),
        Column("scanned", Boolean, nullable=False),
        Column("gate", String(20)),
        ForeignKeyConstraint(["version_id", "seat"], ["seat.version_id", "seat.idx"], name="fk_ticket_seat"),
        ForeignKeyConstraint(["headcount_id", "mate"], ["ticket.headcount_id", "ticket.number"], name="fk_ticket_mate",
                             deferrable=True, initially="DEFERRED"),
        UniqueConstraint("headcount_id", "seat", name="uq_ticket_seat"),
        CheckConstraint("mate <> number", name="ck_ticket_mate"),
    )
    op.create_table(
        "camera_count",
        Column("headcount_id", String(32), ForeignKey("headcount.id"), primary_key=True),
        Column("at", String(5), primary_key=True),
        Column("door", String(8), primary_key=True),
        Column("count_in", Integer, nullable=False),
        Column("count_out", Integer, nullable=False),
        CheckConstraint("count_in >= 0 AND count_out >= 0", name="ck_camera_count"),
    )
    op.create_table(
        "audience",
        Column("headcount_id", String(32), ForeignKey("headcount.id"), primary_key=True),
        Column("seat", Integer, primary_key=True, autoincrement=False),
        Column("version_id", String(32), nullable=False),
        Column("person_group", String(12), nullable=False),
        Column("mate", Integer),
        Column("origin", String(10), nullable=False),
        ForeignKeyConstraint(["version_id", "seat"], ["seat.version_id", "seat.idx"], name="fk_audience_seat"),
        ForeignKeyConstraint(["headcount_id", "mate"], ["audience.headcount_id", "audience.seat"], name="fk_audience_mate",
                             deferrable=True, initially="DEFERRED"),
        CheckConstraint("mate <> seat", name="ck_audience_mate"),
        CheckConstraint("person_group IN ('adult', 'young', 'older', 'child', 'assisted', 'wheelchair')",
                        name="ck_audience_group"),
        CheckConstraint("origin IN ('ticket', 'camera', 'share', 'old')", name="ck_audience_origin"),
    )
    op.create_table(
        "live_count",
        Column("scenario_id", String(32), ForeignKey("scenario.id"), primary_key=True),
        Column("received", Float, primary_key=True),
        Column("door", String(8), primary_key=True),
        Column("at", Float, nullable=False),
        Column("count_out", Integer, nullable=False),
        CheckConstraint("count_out >= 0", name="ck_live_count"),
    )
    op.add_column("scenario", Column("incident", JSON))
    op.add_column("scenario", Column("narrowed", JSON))
    # Cột people cũ được giữ nguyên. services/dataset.py chép nội dung sang bảng mới ở lần mở kế tiếp.
    with op.batch_alter_table("headcount") as batch:
        batch.alter_column("people", existing_type=JSON, nullable=True)
    op.add_column("options", Column("input_hash", String(64)))


def downgrade():
    raise NotImplementedError("Không thể bỏ dữ liệu ghế, vé và khán giả")

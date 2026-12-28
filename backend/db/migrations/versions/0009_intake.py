"""Đợt nhận dữ liệu cho cả trận: một đợt gồm mọi khu, sửa được vé và số camera, sự kiện qua nửa đêm."""
import sqlalchemy as sa
from alembic import op

revision = "0009_intake"
down_revision = "0008_feed"
branch_labels = depends_on = None


def minutes(limit: int) -> None:
    with op.batch_alter_table("ticket_event") as t:
        t.drop_constraint("ck_event_at", type_="check")
        t.create_check_constraint("ck_event_at", f"at >= 0 AND at < {limit}")


def upgrade():
    op.create_table(
        "intake",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("organization_id", sa.String(32), sa.ForeignKey("organization.id"), nullable=False),
        sa.Column("author_id", sa.String(32), sa.ForeignKey("user.id"), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("day", sa.String(10), nullable=False),
        sa.Column("areas", sa.JSON, nullable=False),
        sa.Column("opened", sa.Float, nullable=False),
        sa.Column("closed", sa.Float),
        sa.Column("touched", sa.Float),
        sa.Column("salt", sa.String(64), nullable=False),
        sa.Column("write_key", sa.String(64), nullable=False),
        sa.Column("read_key", sa.String(64), nullable=False),
    )
    op.create_index("ix_intake_organization_id", "intake", ["organization_id"])
    op.create_table(
        "intake_row",
        sa.Column("intake_id", sa.String(32), sa.ForeignKey("intake.id"), primary_key=True),
        sa.Column("kind", sa.String(10), primary_key=True),
        sa.Column("key", sa.String(200), primary_key=True),
        sa.Column("body", sa.JSON, nullable=False),
        sa.Column("updated", sa.Float, nullable=False),
        sa.CheckConstraint("kind IN ('ve', 'su_kien', 'camera')", name="ck_intake_kind"),
    )
    with op.batch_alter_table("headcount") as t:
        t.add_column(sa.Column("intake_id", sa.String(32)))
        t.create_foreign_key("fk_headcount_intake", "intake", ["intake_id"], ["id"])
        t.create_index("ix_headcount_intake_id", ["intake_id"])
    minutes(2880)


def downgrade():
    op.execute("DELETE FROM ticket_event WHERE at >= 1440")
    minutes(1440)
    with op.batch_alter_table("headcount") as t:
        t.drop_index("ix_headcount_intake_id")
        t.drop_constraint("fk_headcount_intake", type_="foreignkey")
        t.drop_column("intake_id")
    op.drop_table("intake_row")
    op.drop_index("ix_intake_organization_id", "intake")
    op.drop_table("intake")

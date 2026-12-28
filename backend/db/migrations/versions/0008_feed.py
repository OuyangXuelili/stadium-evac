"""Dữ liệu trận đấu nhận dần qua API: đợt nhận và từng dòng nhận được."""
import sqlalchemy as sa
from alembic import op

revision = "0008_feed"
down_revision = "0007_events"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "feed",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("organization_id", sa.String(32), sa.ForeignKey("organization.id"), nullable=False),
        sa.Column("version_id", sa.String(32), sa.ForeignKey("stand_version.id"), nullable=False),
        sa.Column("author_id", sa.String(32), sa.ForeignKey("user.id"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("opened", sa.Float, nullable=False),
        sa.Column("closed", sa.Float),
        sa.Column("salt", sa.String(64), nullable=False),
        sa.Column("keys", sa.JSON, nullable=False),
    )
    op.create_index("ix_feed_organization_id", "feed", ["organization_id"])
    op.create_table(
        "feed_row",
        sa.Column("feed_id", sa.String(32), sa.ForeignKey("feed.id"), primary_key=True),
        sa.Column("kind", sa.String(10), primary_key=True),
        sa.Column("key", sa.String(80), primary_key=True),
        sa.Column("ref", sa.String(32), nullable=False),
        sa.Column("body", sa.JSON, nullable=False),
        sa.Column("received", sa.Float, nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.CheckConstraint("kind IN ('tickets', 'gate', 'camera', 'events')", name="ck_feed_kind"),
    )


def downgrade():
    op.drop_table("feed_row")
    op.drop_index("ix_feed_organization_id", "feed")
    op.drop_table("feed")

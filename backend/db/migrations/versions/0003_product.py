"""Khán đài của sản phẩm và các lần chốt số khán giả."""
from alembic import op
from sqlalchemy import JSON, Column, Float, ForeignKey, Integer, String

revision = "0003"
down_revision = "0002"


def upgrade():
    op.create_table(
        "headcount",
        Column("id", String(32), primary_key=True),
        Column("organization_id", String(32), ForeignKey("organization.id"), index=True, nullable=False),
        Column("version_id", String(32), ForeignKey("stand_version.id"), nullable=False),
        Column("author_id", String(32), ForeignKey("user.id"), nullable=False),
        Column("name", String(120), nullable=False),
        Column("source", String(10), nullable=False),
        Column("created", Float, nullable=False),
        Column("sold", Integer),
        Column("scanned", Integer),
        Column("camera", Integer),
        Column("chosen", String(10)),
        Column("reason", String(500)),
        Column("notes", JSON, nullable=False),
        Column("groups", JSON),
        Column("people", JSON, nullable=False),
    )
    op.add_column("organization", Column("stand_id", String(32)))
    op.add_column("stand", Column("facts", JSON))
    with op.batch_alter_table("scenario") as batch:
        batch.add_column(Column("headcount_id", String(32)))
        batch.create_foreign_key("fk_scenario_headcount", "headcount", ["headcount_id"], ["id"])


def downgrade():
    raise NotImplementedError("Không thể bỏ các lần chốt số khán giả")

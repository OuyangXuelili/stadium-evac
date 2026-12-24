"""Hàng đợi nằm trong database: lượt nào ai đang giữ, còn sống không, đã thử mấy lần."""
import sqlalchemy as sa
from alembic import op

revision = "0006_queue"
down_revision = "0005_led"
branch_labels = depends_on = None


def upgrade():
    op.add_column("runs", sa.Column("owner", sa.String(32)))
    op.add_column("runs", sa.Column("beat", sa.Float))
    op.add_column("runs", sa.Column("tries", sa.Integer, nullable=False, server_default="0"))
    op.add_column("runs", sa.Column("later", sa.Boolean, nullable=False, server_default=sa.false()))
    op.create_index("ix_runs_status", "runs", ["status"])
    op.create_table("worker", sa.Column("id", sa.String(32), primary_key=True), sa.Column("core", sa.String(128), nullable=False),
                    sa.Column("slots", sa.Integer, nullable=False), sa.Column("beat", sa.Float, nullable=False))


def downgrade():
    op.drop_table("worker")
    op.drop_index("ix_runs_status", "runs")
    with op.batch_alter_table("runs") as t:
        for name in ("later", "tries", "beat", "owner"):
            t.drop_column(name)

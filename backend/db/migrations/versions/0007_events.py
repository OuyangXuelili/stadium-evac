"""Sự kiện của từng vé kèm giờ, và danh sách khán giả chốt tại một thời điểm."""
import sqlalchemy as sa
from alembic import op

revision = "0007_events"
down_revision = "0006_queue"
branch_labels = depends_on = None


def kinds(names: str) -> None:
    with op.batch_alter_table("source_file") as t:
        t.drop_constraint("ck_source_kind", type_="check")
        t.create_check_constraint("ck_source_kind", f"kind IN ({names})")


def upgrade():
    op.create_table(
        "ticket_event",
        sa.Column("headcount_id", sa.String(32), primary_key=True),
        sa.Column("number", sa.Integer, primary_key=True, autoincrement=False),
        sa.Column("at", sa.Integer, primary_key=True, autoincrement=False),
        sa.Column("kind", sa.String(10), primary_key=True),
        sa.ForeignKeyConstraint(["headcount_id", "number"], ["ticket.headcount_id", "ticket.number"], name="fk_event_ticket"),
        sa.CheckConstraint("kind IN ('quet_ve', 'quet_mat', 'vao_ghe', 'roi_ghe')", name="ck_event_kind"),
        sa.CheckConstraint("at >= 0 AND at < 1440", name="ck_event_at"),
    )
    kinds("'tickets', 'gate', 'camera', 'events'")
    with op.batch_alter_table("headcount") as t:
        t.add_column(sa.Column("at", sa.Integer))
        t.add_column(sa.Column("origin_id", sa.String(32)))
        t.create_foreign_key("fk_headcount_origin", "headcount", ["origin_id"], ["id"], deferrable=True, initially="DEFERRED")


def downgrade():
    with op.batch_alter_table("headcount") as t:
        t.drop_constraint("fk_headcount_origin", type_="foreignkey")
        t.drop_column("origin_id")
        t.drop_column("at")
    op.execute("DELETE FROM source_file WHERE kind = 'events'")
    kinds("'tickets', 'gate', 'camera'")
    op.drop_table("ticket_event")

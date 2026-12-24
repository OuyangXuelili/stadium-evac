"""Lệnh đèn LED mới nhất của kịch bản được lưu lại, tắt máy chủ không mất."""
import sqlalchemy as sa
from alembic import op

revision = "0005_led"
down_revision = "0004_data"
branch_labels = depends_on = None


def upgrade():
    op.add_column("scenario", sa.Column("led_order", sa.JSON))


def downgrade():
    with op.batch_alter_table("scenario") as t:
        t.drop_column("led_order")

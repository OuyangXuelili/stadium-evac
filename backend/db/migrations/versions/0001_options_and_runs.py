"""Phuong an va cac luot chay.

Ban dau tien chi co bang runs, moi phuong an mot luot. Neu gap bang cu thi chuyen
moi luot thanh mot phuong an co mot luot, giu nguyen ma de file khung hinh van dung.
"""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None


def upgrade():
    db = op.get_bind()
    old = []
    if sa.inspect(db).has_table("runs"):
        table = sa.Table("runs", sa.MetaData(), autoload_with=db)
        old = [dict(r) for r in db.execute(sa.select(table)).mappings()]
        op.drop_table("runs")
    options = op.create_table(
        "options",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("created", sa.DateTime(timezone=True), nullable=False),
        sa.Column("request", sa.JSON, nullable=False),
        sa.Column("people", sa.Integer, nullable=False),
    )
    op.create_index("ix_options_created", "options", ["created"])
    runs = op.create_table(
        "runs",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("option_id", sa.String(32), sa.ForeignKey("options.id"), nullable=False),
        sa.Column("seed", sa.Integer, nullable=False),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("remaining", sa.Integer, nullable=False),
        sa.Column("sim_time", sa.Float, nullable=False),
        sa.Column("summary", sa.JSON),
        sa.Column("error", sa.String(500)),
    )
    op.create_index("ix_runs_option_id", "runs", ["option_id"])
    for r in old:
        request = dict(r["request"])
        seed = request.pop("seed", 1)
        db.execute(options.insert().values(
            id=r["id"], created=r["created"], request=request, people=r["people"]))
        db.execute(runs.insert().values(
            option_id=r["id"], seed=seed,
            **{k: r[k] for k in ("id", "status", "remaining", "sim_time", "summary", "error")}))


def downgrade():
    raise NotImplementedError("Khong ho tro quay lai ban truoc")

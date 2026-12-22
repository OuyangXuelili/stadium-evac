"""Tài khoản, sân và quy trình duyệt phiếu."""
from alembic import op
from sqlalchemy import JSON, Column, Float, ForeignKey, Integer, String

revision = "0002"
down_revision = "0001"


def upgrade():
    op.create_table(
        "organization",
        Column("id", String(32), primary_key=True),
        Column("name", String(120), nullable=False),
    )
    op.create_table(
        "user",
        Column("id", String(32), primary_key=True),
        Column("email", String(254), unique=True, nullable=False),
        Column("password_hash", String(255), nullable=False),
    )
    op.create_table(
        "member",
        Column("id", String(32), primary_key=True),
        Column("organization_id", String(32), ForeignKey("organization.id"), index=True, nullable=False),
        Column("user_id", String(32), ForeignKey("user.id"), unique=True, nullable=False),
        Column("role", String(20), nullable=False),
    )
    op.create_table(
        "login_session",
        Column("id", String(64), primary_key=True),
        Column("member_id", String(32), ForeignKey("member.id"), nullable=False),
        Column("expires", Float, nullable=False),
    )
    op.create_table(
        "login_failure",
        Column("id", String(32), primary_key=True),
        Column("key", String(64), index=True, nullable=False),
        Column("at", Float, nullable=False),
    )
    op.create_table(
        "venue",
        Column("id", String(32), primary_key=True),
        Column("organization_id", String(32), ForeignKey("organization.id"), index=True, nullable=False),
        Column("name", String(120), nullable=False),
    )
    op.create_table(
        "stand",
        Column("id", String(32), primary_key=True),
        Column("organization_id", String(32), ForeignKey("organization.id"), index=True, nullable=False),
        Column("venue_id", String(32), ForeignKey("venue.id"), nullable=False),
        Column("name", String(120), nullable=False),
        Column("current_id", String(32)),
    )
    op.create_table(
        "stand_version",
        Column("id", String(32), primary_key=True),
        Column("organization_id", String(32), ForeignKey("organization.id"), index=True, nullable=False),
        Column("stand_id", String(32), ForeignKey("stand.id"), nullable=False),
        Column("spec", JSON, nullable=False),
        Column("created", Float, nullable=False),
        Column("confirmed_by", String(32), ForeignKey("user.id")),
        Column("confirmed_at", Float),
    )
    op.create_table(
        "scenario",
        Column("id", String(32), primary_key=True),
        Column("organization_id", String(32), ForeignKey("organization.id"), index=True, nullable=False),
        Column("version_id", String(32), ForeignKey("stand_version.id"), nullable=False),
        Column("name", String(120), nullable=False),
        Column("blocked", JSON, nullable=False),
        Column("people", Integer, nullable=False),
    )
    op.create_table(
        "approval",
        Column("id", String(32), primary_key=True),
        Column("organization_id", String(32), ForeignKey("organization.id"), index=True, nullable=False),
        Column("option_id", String(32), ForeignKey("options.id"), unique=True, nullable=False),
        Column("author_id", String(32), ForeignKey("user.id"), nullable=False),
        Column("status", String(20), nullable=False),
        Column("reviewer_id", String(32), ForeignKey("user.id")),
        Column("reason", String(500)),
        Column("changed", Float, nullable=False),
    )
    op.create_table(
        "audit_log",
        Column("id", String(32), primary_key=True),
        Column("organization_id", String(32), ForeignKey("organization.id"), index=True, nullable=False),
        Column("user_id", String(32), ForeignKey("user.id"), nullable=False),
        Column("action", String(32), nullable=False),
        Column("target", String(64), nullable=False),
        Column("at", Float, nullable=False),
    )
    op.execute("INSERT INTO organization (id, name) VALUES ('initial', 'Ban quản lý sân')")
    with op.batch_alter_table("options") as batch:
        batch.add_column(Column("organization_id", String(32), nullable=False, server_default="initial"))
        batch.add_column(Column("scenario_id", String(32)))
        batch.create_foreign_key("fk_option_org", "organization", ["organization_id"], ["id"])
        batch.create_foreign_key("fk_option_scenario", "scenario", ["scenario_id"], ["id"])
        batch.create_index("ix_option_scope", ["organization_id", "scenario_id"])
    op.add_column("runs", Column("engine_version", String(128)))


def downgrade():
    raise NotImplementedError("Không thể bỏ dữ liệu tài khoản và phiếu duyệt")

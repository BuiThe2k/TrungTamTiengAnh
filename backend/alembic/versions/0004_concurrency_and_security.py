"""Concurrency & security hardening (email PROCESSING claim status, shared rate_limit_hits)

Revision ID: 0004_concurrency_security
Revises: 0003_oop_ai_foundation
Create Date: 2026-12-02 09:35:00
"""
from alembic import op
import sqlalchemy as sa

revision = "0004_concurrency_security"
down_revision = "0003_oop_ai_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("email_logs") as batch_op:
        batch_op.alter_column(
            "status",
            existing_type=sa.Enum("PENDING", "SENT", "FAILED", name="emailstatus"),
            type_=sa.Enum("PENDING", "PROCESSING", "SENT", "FAILED", name="emailstatus"),
            existing_nullable=False,
            nullable=False,
        )

    op.create_table(
        "rate_limit_hits",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("bucket_key", sa.String(length=180), nullable=False),
        sa.Column("hit_at_ms", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_rl_bucket_time", "rate_limit_hits", ["bucket_key", "hit_at_ms"])


def downgrade() -> None:
    op.drop_index("ix_rl_bucket_time", table_name="rate_limit_hits")
    op.drop_table("rate_limit_hits")
    op.execute(sa.text("UPDATE email_logs SET status = 'FAILED' WHERE status = 'PROCESSING'"))
    with op.batch_alter_table("email_logs") as batch_op:
        batch_op.alter_column(
            "status",
            existing_type=sa.Enum("PENDING", "PROCESSING", "SENT", "FAILED", name="emailstatus"),
            type_=sa.Enum("PENDING", "SENT", "FAILED", name="emailstatus"),
            existing_nullable=False,
            nullable=False,
        )

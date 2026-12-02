"""Production hardening & operational extensions (token_version, tx_type/void, attendances, schedule_exceptions)

Revision ID: 0002_production_ops
Revises: 0001_initial
Create Date: 2026-11-29 18:25:00
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_production_ops"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("token_version", sa.Integer(), server_default="1", nullable=False))

    with op.batch_alter_table("payment_transactions") as batch_op:
        batch_op.add_column(
            sa.Column(
                "tx_type",
                sa.Enum("PAYMENT", "REFUND", "VOID", name="txtype"),
                server_default="PAYMENT",
                nullable=False,
            )
        )
        batch_op.add_column(sa.Column("void_of_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("note", sa.String(length=200), nullable=True))
        batch_op.create_foreign_key("fk_tx_void_of", "payment_transactions", ["void_of_id"], ["id"])

    op.create_table(
        "attendances",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("enrollment_id", sa.Integer(), nullable=False),
        sa.Column("session_date", sa.Date(), nullable=False),
        sa.Column(
            "status",
            sa.Enum("PRESENT", "ABSENT", "LATE", "EXCUSED", name="attendancestatus"),
            nullable=False,
        ),
        sa.Column("note", sa.String(length=200), nullable=True),
        sa.Column("recorded_by", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["enrollment_id"], ["enrollments.id"]),
        sa.ForeignKeyConstraint(["recorded_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("enrollment_id", "session_date"),
    )

    op.create_table(
        "schedule_exceptions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("schedule_id", sa.Integer(), nullable=False),
        sa.Column("original_date", sa.Date(), nullable=False),
        sa.Column("exception_type", sa.Enum("CANCELLED", "RESCHEDULED", name="exceptiontype"), nullable=False),
        sa.Column("new_date", sa.Date(), nullable=True),
        sa.Column("new_start_time", sa.Time(), nullable=True),
        sa.Column("new_end_time", sa.Time(), nullable=True),
        sa.Column("new_room_id", sa.Integer(), nullable=True),
        sa.Column("reason", sa.String(length=200), nullable=True),
        sa.ForeignKeyConstraint(["new_room_id"], ["rooms.id"]),
        sa.ForeignKeyConstraint(["schedule_id"], ["class_schedules.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("schedule_id", "original_date"),
    )


def downgrade() -> None:
    op.drop_table("schedule_exceptions")
    op.drop_table("attendances")
    with op.batch_alter_table("payment_transactions") as batch_op:
        batch_op.drop_constraint("fk_tx_void_of", type_="foreignkey")
        batch_op.drop_column("note")
        batch_op.drop_column("void_of_id")
        batch_op.drop_column("tx_type")
    op.drop_column("users", "token_version")

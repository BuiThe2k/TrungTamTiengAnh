"""OOP domain refinements & AI-ready schema foundation (course metadata, skill_scores, ai_interaction_logs)

Revision ID: 0003_oop_ai_foundation
Revises: 0002_production_ops
Create Date: 2026-12-01 21:42:00
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_oop_ai_foundation"
down_revision = "0002_production_ops"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("courses", sa.Column("target_cefr_or_band", sa.String(length=30), nullable=True))
    op.add_column("courses", sa.Column("description", sa.Text(), nullable=True))
    op.add_column("grades", sa.Column("skill_scores", sa.JSON(), nullable=True))

    op.create_table(
        "ai_interaction_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=True),
        sa.Column(
            "feature",
            sa.Enum("ROADMAP_ADVICE", "GRADE_COMMENT", "RISK_SUMMARY", "ASSISTANT_QA", name="aifeature"),
            nullable=False,
        ),
        sa.Column("provider", sa.String(length=40), nullable=False),
        sa.Column("model", sa.String(length=60), nullable=False),
        sa.Column("prompt_summary", sa.Text(), nullable=False),
        sa.Column("response_text", sa.Text(), nullable=True),
        sa.Column(
            "status",
            sa.Enum("SUCCESS", "FALLBACK", "FAILED", name="aistatus"),
            server_default="SUCCESS",
            nullable=False,
        ),
        sa.Column("latency_ms", sa.Integer(), server_default="0", nullable=False),
        sa.Column("token_usage", sa.Integer(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("ai_interaction_logs")
    op.drop_column("grades", "skill_scores")
    op.drop_column("courses", "description")
    op.drop_column("courses", "target_cefr_or_band")

"""Add database checks for course duration and enrollment attendance counts.

Revision ID: 0006_domain_integrity_checks
Revises: 0005_kids_english_category
Create Date: 2026-12-02 12:45:00
"""
from alembic import op

revision = "0006_domain_integrity_checks"
down_revision = "0005_kids_english_category"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("courses") as batch_op:
        batch_op.create_check_constraint(
            "ck_course_duration_sessions",
            "duration_sessions > 0",
        )
    with op.batch_alter_table("enrollments") as batch_op:
        batch_op.create_check_constraint(
            "ck_enrollment_attended_sessions",
            "attended_sessions >= 0 AND attended_sessions <= total_sessions",
        )


def downgrade() -> None:
    with op.batch_alter_table("enrollments") as batch_op:
        batch_op.drop_constraint("ck_enrollment_attended_sessions", type_="check")
    with op.batch_alter_table("courses") as batch_op:
        batch_op.drop_constraint("ck_course_duration_sessions", type_="check")

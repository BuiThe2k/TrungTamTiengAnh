"""Rename courses.category TALENT to KIDS_ENGLISH

Revision ID: 0005_kids_english_category
Revises: 0004_concurrency_security
Create Date: 2026-12-02 11:15:00
"""
from alembic import op
import sqlalchemy as sa

revision = "0005_kids_english_category"
down_revision = "0004_concurrency_security"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("courses") as batch_op:
        batch_op.alter_column(
            "category",
            existing_type=sa.Enum("ACADEMIC_ENGLISH", "COMMUNICATION", "TALENT", name="coursecategory"),
            type_=sa.Enum("ACADEMIC_ENGLISH", "COMMUNICATION", "TALENT", "KIDS_ENGLISH", name="coursecategory"),
            existing_nullable=False,
            nullable=False,
        )
    op.execute(sa.text("UPDATE courses SET category = 'KIDS_ENGLISH' WHERE category = 'TALENT'"))
    with op.batch_alter_table("courses") as batch_op:
        batch_op.alter_column(
            "category",
            existing_type=sa.Enum("ACADEMIC_ENGLISH", "COMMUNICATION", "TALENT", "KIDS_ENGLISH", name="coursecategory"),
            type_=sa.Enum("ACADEMIC_ENGLISH", "COMMUNICATION", "KIDS_ENGLISH", name="coursecategory"),
            existing_nullable=False,
            nullable=False,
        )


def downgrade() -> None:
    with op.batch_alter_table("courses") as batch_op:
        batch_op.alter_column(
            "category",
            existing_type=sa.Enum("ACADEMIC_ENGLISH", "COMMUNICATION", "KIDS_ENGLISH", name="coursecategory"),
            type_=sa.Enum("ACADEMIC_ENGLISH", "COMMUNICATION", "TALENT", "KIDS_ENGLISH", name="coursecategory"),
            existing_nullable=False,
            nullable=False,
        )
    op.execute(sa.text("UPDATE courses SET category = 'TALENT' WHERE category = 'KIDS_ENGLISH'"))
    with op.batch_alter_table("courses") as batch_op:
        batch_op.alter_column(
            "category",
            existing_type=sa.Enum("ACADEMIC_ENGLISH", "COMMUNICATION", "TALENT", "KIDS_ENGLISH", name="coursecategory"),
            type_=sa.Enum("ACADEMIC_ENGLISH", "COMMUNICATION", "TALENT", name="coursecategory"),
            existing_nullable=False,
            nullable=False,
        )

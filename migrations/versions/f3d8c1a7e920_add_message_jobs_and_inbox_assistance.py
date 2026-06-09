"""add message jobs and inbox assistance

Revision ID: f3d8c1a7e920
Revises: a4c9e2f7b631
Create Date: 2026-06-09 11:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f3d8c1a7e920"
down_revision: Union[str, Sequence[str], None] = "a4c9e2f7b631"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "message_processing_jobs",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("business_id", sa.String(), nullable=False),
        sa.Column("thread_id", sa.String(), nullable=False),
        sa.Column("message_id", sa.String(), nullable=True),
        sa.Column("job_type", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("error", sa.String(), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["business_id"], ["core.businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["message_id"], ["commerce.messages.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["thread_id"], ["commerce.message_threads.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        schema="commerce",
    )
    op.create_index("ix_commerce_message_processing_jobs_business_id", "message_processing_jobs", ["business_id"], schema="commerce")
    op.create_index("ix_commerce_message_processing_jobs_thread_id", "message_processing_jobs", ["thread_id"], schema="commerce")
    op.create_index("ix_commerce_message_processing_jobs_message_id", "message_processing_jobs", ["message_id"], schema="commerce")

    op.create_table(
        "thread_summaries",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("business_id", sa.String(), nullable=False),
        sa.Column("thread_id", sa.String(), nullable=False),
        sa.Column("summary", sa.String(), nullable=False),
        sa.Column("generated_by", sa.String(), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["business_id"], ["core.businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["thread_id"], ["commerce.message_threads.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        schema="commerce",
    )
    op.create_index("ix_commerce_thread_summaries_business_id", "thread_summaries", ["business_id"], schema="commerce")
    op.create_index("ix_commerce_thread_summaries_thread_id", "thread_summaries", ["thread_id"], schema="commerce")

    op.create_table(
        "suggested_replies",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("business_id", sa.String(), nullable=False),
        sa.Column("thread_id", sa.String(), nullable=False),
        sa.Column("body", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("generated_by", sa.String(), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["business_id"], ["core.businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["thread_id"], ["commerce.message_threads.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        schema="commerce",
    )
    op.create_index("ix_commerce_suggested_replies_business_id", "suggested_replies", ["business_id"], schema="commerce")
    op.create_index("ix_commerce_suggested_replies_thread_id", "suggested_replies", ["thread_id"], schema="commerce")


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_commerce_suggested_replies_thread_id", table_name="suggested_replies", schema="commerce")
    op.drop_index("ix_commerce_suggested_replies_business_id", table_name="suggested_replies", schema="commerce")
    op.drop_table("suggested_replies", schema="commerce")
    op.drop_index("ix_commerce_thread_summaries_thread_id", table_name="thread_summaries", schema="commerce")
    op.drop_index("ix_commerce_thread_summaries_business_id", table_name="thread_summaries", schema="commerce")
    op.drop_table("thread_summaries", schema="commerce")
    op.drop_index("ix_commerce_message_processing_jobs_message_id", table_name="message_processing_jobs", schema="commerce")
    op.drop_index("ix_commerce_message_processing_jobs_thread_id", table_name="message_processing_jobs", schema="commerce")
    op.drop_index("ix_commerce_message_processing_jobs_business_id", table_name="message_processing_jobs", schema="commerce")
    op.drop_table("message_processing_jobs", schema="commerce")

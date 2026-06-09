"""add draft order chat review fields

Revision ID: 9c4b27e5a1f3
Revises: 6d8e2a4f1b90
Create Date: 2026-06-02 10:30:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "9c4b27e5a1f3"
down_revision: Union[str, Sequence[str], None] = "6d8e2a4f1b90"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "draft_orders",
        sa.Column("thread_id", sa.String(), nullable=True),
        schema="commerce",
    )
    op.add_column(
        "draft_orders",
        sa.Column("customer_note", sa.String(), nullable=True),
        schema="commerce",
    )
    op.add_column(
        "draft_orders",
        sa.Column("rejection_reason", sa.String(), nullable=True),
        schema="commerce",
    )
    op.add_column(
        "draft_orders",
        sa.Column("rejected_by_user_id", sa.String(), nullable=True),
        schema="commerce",
    )
    op.add_column(
        "draft_orders",
        sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True),
        schema="commerce",
    )
    op.create_index(
        "ix_commerce_draft_orders_thread_id",
        "draft_orders",
        ["thread_id"],
        schema="commerce",
    )
    op.create_index(
        "ix_commerce_draft_orders_rejected_by_user_id",
        "draft_orders",
        ["rejected_by_user_id"],
        schema="commerce",
    )
    op.create_foreign_key(
        "fk_commerce_draft_orders_thread_id_message_threads",
        "draft_orders",
        "message_threads",
        ["thread_id"],
        ["id"],
        source_schema="commerce",
        referent_schema="commerce",
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_commerce_draft_orders_rejected_by_user_id_users",
        "draft_orders",
        "users",
        ["rejected_by_user_id"],
        ["id"],
        source_schema="commerce",
        referent_schema="core",
        ondelete="SET NULL",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        "fk_commerce_draft_orders_rejected_by_user_id_users",
        "draft_orders",
        schema="commerce",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_commerce_draft_orders_thread_id_message_threads",
        "draft_orders",
        schema="commerce",
        type_="foreignkey",
    )
    op.drop_index(
        "ix_commerce_draft_orders_rejected_by_user_id",
        table_name="draft_orders",
        schema="commerce",
    )
    op.drop_index("ix_commerce_draft_orders_thread_id", table_name="draft_orders", schema="commerce")
    op.drop_column("draft_orders", "rejected_at", schema="commerce")
    op.drop_column("draft_orders", "rejected_by_user_id", schema="commerce")
    op.drop_column("draft_orders", "rejection_reason", schema="commerce")
    op.drop_column("draft_orders", "customer_note", schema="commerce")
    op.drop_column("draft_orders", "thread_id", schema="commerce")

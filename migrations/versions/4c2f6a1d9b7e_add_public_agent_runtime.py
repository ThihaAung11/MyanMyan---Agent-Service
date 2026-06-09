"""add public agent runtime

Revision ID: 4c2f6a1d9b7e
Revises: bc6592a2100a
Create Date: 2026-05-21 15:55:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "4c2f6a1d9b7e"
down_revision: Union[str, Sequence[str], None] = "bc6592a2100a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "customer_sessions",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("business_id", sa.String(), nullable=False),
        sa.Column("customer_id", sa.String(), nullable=False),
        sa.Column("channel", sa.String(), nullable=False),
        sa.Column("anonymous_id", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["business_id"], ["core.businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["customer_id"], ["commerce.customers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "business_id",
            "anonymous_id",
            name="uq_customer_sessions_business_anonymous",
        ),
        schema="commerce",
    )
    op.create_index(
        op.f("ix_commerce_customer_sessions_anonymous_id"),
        "customer_sessions",
        ["anonymous_id"],
        unique=False,
        schema="commerce",
    )
    op.create_index(
        op.f("ix_commerce_customer_sessions_business_id"),
        "customer_sessions",
        ["business_id"],
        unique=False,
        schema="commerce",
    )
    op.create_index(
        op.f("ix_commerce_customer_sessions_customer_id"),
        "customer_sessions",
        ["customer_id"],
        unique=False,
        schema="commerce",
    )

    op.create_table(
        "message_threads",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("business_id", sa.String(), nullable=False),
        sa.Column("customer_id", sa.String(), nullable=False),
        sa.Column("customer_session_id", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("agent_mode", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["business_id"], ["core.businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["customer_id"], ["commerce.customers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["customer_session_id"],
            ["commerce.customer_sessions.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "business_id",
            "customer_session_id",
            name="uq_message_threads_business_session",
        ),
        schema="commerce",
    )
    op.create_index(
        op.f("ix_commerce_message_threads_business_id"),
        "message_threads",
        ["business_id"],
        unique=False,
        schema="commerce",
    )
    op.create_index(
        op.f("ix_commerce_message_threads_customer_id"),
        "message_threads",
        ["customer_id"],
        unique=False,
        schema="commerce",
    )
    op.create_index(
        op.f("ix_commerce_message_threads_customer_session_id"),
        "message_threads",
        ["customer_session_id"],
        unique=False,
        schema="commerce",
    )

    op.create_table(
        "messages",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("business_id", sa.String(), nullable=False),
        sa.Column("thread_id", sa.String(), nullable=False),
        sa.Column("sender_type", sa.String(), nullable=False),
        sa.Column("body", sa.String(), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["business_id"], ["core.businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["thread_id"], ["commerce.message_threads.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        schema="commerce",
    )
    op.create_index(
        op.f("ix_commerce_messages_business_id"),
        "messages",
        ["business_id"],
        unique=False,
        schema="commerce",
    )
    op.create_index(
        op.f("ix_commerce_messages_thread_id"),
        "messages",
        ["thread_id"],
        unique=False,
        schema="commerce",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_commerce_messages_thread_id"), table_name="messages", schema="commerce")
    op.drop_index(
        op.f("ix_commerce_messages_business_id"),
        table_name="messages",
        schema="commerce",
    )
    op.drop_table("messages", schema="commerce")

    op.drop_index(
        op.f("ix_commerce_message_threads_customer_session_id"),
        table_name="message_threads",
        schema="commerce",
    )
    op.drop_index(
        op.f("ix_commerce_message_threads_customer_id"),
        table_name="message_threads",
        schema="commerce",
    )
    op.drop_index(
        op.f("ix_commerce_message_threads_business_id"),
        table_name="message_threads",
        schema="commerce",
    )
    op.drop_table("message_threads", schema="commerce")

    op.drop_index(
        op.f("ix_commerce_customer_sessions_customer_id"),
        table_name="customer_sessions",
        schema="commerce",
    )
    op.drop_index(
        op.f("ix_commerce_customer_sessions_business_id"),
        table_name="customer_sessions",
        schema="commerce",
    )
    op.drop_index(
        op.f("ix_commerce_customer_sessions_anonymous_id"),
        table_name="customer_sessions",
        schema="commerce",
    )
    op.drop_table("customer_sessions", schema="commerce")

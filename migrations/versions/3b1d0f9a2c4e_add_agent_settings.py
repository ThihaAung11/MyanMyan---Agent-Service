"""add agent settings

Revision ID: 3b1d0f9a2c4e
Revises: fadf72d1a61a
Create Date: 2026-05-20 15:45:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "3b1d0f9a2c4e"
down_revision: Union[str, Sequence[str], None] = "fadf72d1a61a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "agent_settings",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("business_id", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("public_slug", sa.String(), nullable=False),
        sa.Column("greeting_message", sa.String(), nullable=False),
        sa.Column("fallback_message", sa.String(), nullable=False),
        sa.Column("handoff_message", sa.String(), nullable=False),
        sa.Column("default_language", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["business_id"], ["core.businesses.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("business_id", name="uq_agent_settings_business_id"),
        sa.UniqueConstraint("public_slug", name="uq_agent_settings_public_slug"),
        schema="business",
    )
    op.create_index(
        op.f("ix_business_agent_settings_business_id"),
        "agent_settings",
        ["business_id"],
        unique=False,
        schema="business",
    )
    op.create_index(
        op.f("ix_business_agent_settings_public_slug"),
        "agent_settings",
        ["public_slug"],
        unique=False,
        schema="business",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        op.f("ix_business_agent_settings_public_slug"),
        table_name="agent_settings",
        schema="business",
    )
    op.drop_index(
        op.f("ix_business_agent_settings_business_id"),
        table_name="agent_settings",
        schema="business",
    )
    op.drop_table("agent_settings", schema="business")

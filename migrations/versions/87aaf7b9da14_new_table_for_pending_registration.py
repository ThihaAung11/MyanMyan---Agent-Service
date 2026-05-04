"""Add identity auth tables.

Revision ID: 87aaf7b9da14
Revises: 61fa83dcd832
Create Date: 2026-05-04 14:07:51.974549
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "87aaf7b9da14"
down_revision: Union[str, Sequence[str], None] = "61fa83dcd832"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "email_otps",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("purpose", sa.String(), nullable=False),
        sa.Column("otp_hash", sa.String(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="core",
    )
    op.create_index(
        op.f("ix_core_email_otps_email"),
        "email_otps",
        ["email"],
        unique=False,
        schema="core",
    )
    op.create_index(
        op.f("ix_core_email_otps_purpose"),
        "email_otps",
        ["purpose"],
        unique=False,
        schema="core",
    )

    op.create_table(
        "pending_registrations",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("full_name", sa.String(), nullable=True),
        sa.Column("password_hash", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="core",
    )
    op.create_index(
        op.f("ix_core_pending_registrations_email"),
        "pending_registrations",
        ["email"],
        unique=True,
        schema="core",
    )

    op.create_table(
        "password_credentials",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("user_id", sa.String(), nullable=False),
        sa.Column("password_hash", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["core.users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        schema="core",
    )
    op.create_index(
        op.f("ix_core_password_credentials_user_id"),
        "password_credentials",
        ["user_id"],
        unique=True,
        schema="core",
    )

    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("user_id", sa.String(), nullable=False),
        sa.Column("token_hash", sa.String(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["core.users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        schema="core",
    )
    op.create_index(
        op.f("ix_core_password_reset_tokens_user_id"),
        "password_reset_tokens",
        ["user_id"],
        unique=False,
        schema="core",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        op.f("ix_core_password_reset_tokens_user_id"),
        table_name="password_reset_tokens",
        schema="core",
    )
    op.drop_table("password_reset_tokens", schema="core")

    op.drop_index(
        op.f("ix_core_password_credentials_user_id"),
        table_name="password_credentials",
        schema="core",
    )
    op.drop_table("password_credentials", schema="core")

    op.drop_index(
        op.f("ix_core_pending_registrations_email"),
        table_name="pending_registrations",
        schema="core",
    )
    op.drop_table("pending_registrations", schema="core")

    op.drop_index(
        op.f("ix_core_email_otps_purpose"),
        table_name="email_otps",
        schema="core",
    )
    op.drop_index(
        op.f("ix_core_email_otps_email"),
        table_name="email_otps",
        schema="core",
    )
    op.drop_table("email_otps", schema="core")

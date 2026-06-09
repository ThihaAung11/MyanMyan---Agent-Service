"""add agent trace tables

Revision ID: 8b7e6c3d2a10
Revises: 9c4b27e5a1f3
Create Date: 2026-06-04 10:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "8b7e6c3d2a10"
down_revision: Union[str, Sequence[str], None] = "9c4b27e5a1f3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "agent_runs",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("business_id", sa.String(), nullable=False),
        sa.Column("thread_id", sa.String(), nullable=True),
        sa.Column("customer_id", sa.String(), nullable=True),
        sa.Column("request_id", sa.String(), nullable=True),
        sa.Column("provider_trace_id", sa.String(), nullable=True),
        sa.Column("model_name", sa.String(), nullable=True),
        sa.Column("outcome", sa.String(), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("token_metadata_json", sa.JSON(), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["business_id"], ["core.businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["customer_id"], ["commerce.customers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(
            ["thread_id"], ["commerce.message_threads.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        schema="commerce",
    )
    op.create_index("ix_commerce_agent_runs_business_id", "agent_runs", ["business_id"], schema="commerce")
    op.create_index("ix_commerce_agent_runs_customer_id", "agent_runs", ["customer_id"], schema="commerce")
    op.create_index("ix_commerce_agent_runs_request_id", "agent_runs", ["request_id"], schema="commerce")
    op.create_index("ix_commerce_agent_runs_thread_id", "agent_runs", ["thread_id"], schema="commerce")

    op.create_table(
        "agent_run_steps",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("run_id", sa.String(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["commerce.agent_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        schema="commerce",
    )
    op.create_index(
        "ix_commerce_agent_run_steps_run_id",
        "agent_run_steps",
        ["run_id"],
        schema="commerce",
    )

    op.create_table(
        "agent_retrieval_hits",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("run_id", sa.String(), nullable=False),
        sa.Column("source_type", sa.String(), nullable=False),
        sa.Column("source_id", sa.String(), nullable=False),
        sa.Column("title", sa.String(), nullable=True),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["commerce.agent_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        schema="commerce",
    )
    op.create_index(
        "ix_commerce_agent_retrieval_hits_run_id",
        "agent_retrieval_hits",
        ["run_id"],
        schema="commerce",
    )

    op.create_table(
        "agent_tool_calls",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("run_id", sa.String(), nullable=False),
        sa.Column("tool_name", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("arguments_summary_json", sa.JSON(), nullable=False),
        sa.Column("output_summary_json", sa.JSON(), nullable=False),
        sa.Column("error", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["commerce.agent_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        schema="commerce",
    )
    op.create_index(
        "ix_commerce_agent_tool_calls_run_id",
        "agent_tool_calls",
        ["run_id"],
        schema="commerce",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index("ix_commerce_agent_tool_calls_run_id", table_name="agent_tool_calls", schema="commerce")
    op.drop_table("agent_tool_calls", schema="commerce")
    op.drop_index(
        "ix_commerce_agent_retrieval_hits_run_id",
        table_name="agent_retrieval_hits",
        schema="commerce",
    )
    op.drop_table("agent_retrieval_hits", schema="commerce")
    op.drop_index("ix_commerce_agent_run_steps_run_id", table_name="agent_run_steps", schema="commerce")
    op.drop_table("agent_run_steps", schema="commerce")
    op.drop_index("ix_commerce_agent_runs_thread_id", table_name="agent_runs", schema="commerce")
    op.drop_index("ix_commerce_agent_runs_request_id", table_name="agent_runs", schema="commerce")
    op.drop_index("ix_commerce_agent_runs_customer_id", table_name="agent_runs", schema="commerce")
    op.drop_index("ix_commerce_agent_runs_business_id", table_name="agent_runs", schema="commerce")
    op.drop_table("agent_runs", schema="commerce")

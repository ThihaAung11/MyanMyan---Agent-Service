"""add knowledge chunks pgvector

Revision ID: a4c9e2f7b631
Revises: 8b7e6c3d2a10
Create Date: 2026-06-09 10:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a4c9e2f7b631"
down_revision: Union[str, Sequence[str], None] = "8b7e6c3d2a10"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


class Vector(sa.types.UserDefinedType):
    cache_ok = True

    def __init__(self, dimensions: int) -> None:
        self.dimensions = dimensions

    def get_col_spec(self, **kw: object) -> str:
        return f"vector({self.dimensions})"


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "knowledge_chunks",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("business_id", sa.String(), nullable=False),
        sa.Column("source_type", sa.String(), nullable=False),
        sa.Column("source_id", sa.String(), nullable=False),
        sa.Column("source_version", sa.Integer(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(), nullable=True),
        sa.Column("content", sa.String(), nullable=False),
        sa.Column("content_hash", sa.String(), nullable=False),
        sa.Column("embedding", Vector(1536), nullable=False),
        sa.Column("embedding_json", sa.JSON(), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["business_id"], ["core.businesses.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        schema="business",
    )
    op.create_index(
        "ix_business_knowledge_chunks_business_id",
        "knowledge_chunks",
        ["business_id"],
        schema="business",
    )
    op.create_index(
        "ix_business_knowledge_chunks_source_type",
        "knowledge_chunks",
        ["source_type"],
        schema="business",
    )
    op.create_index(
        "ix_business_knowledge_chunks_source_id",
        "knowledge_chunks",
        ["source_id"],
        schema="business",
    )
    if bind.dialect.name == "postgresql":
        op.execute(
            "CREATE INDEX ix_business_knowledge_chunks_embedding "
            "ON business.knowledge_chunks USING ivfflat (embedding vector_cosine_ops)"
        )


def downgrade() -> None:
    """Downgrade schema."""
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP INDEX IF EXISTS business.ix_business_knowledge_chunks_embedding")
    op.drop_index(
        "ix_business_knowledge_chunks_source_id",
        table_name="knowledge_chunks",
        schema="business",
    )
    op.drop_index(
        "ix_business_knowledge_chunks_source_type",
        table_name="knowledge_chunks",
        schema="business",
    )
    op.drop_index(
        "ix_business_knowledge_chunks_business_id",
        table_name="knowledge_chunks",
        schema="business",
    )
    op.drop_table("knowledge_chunks", schema="business")

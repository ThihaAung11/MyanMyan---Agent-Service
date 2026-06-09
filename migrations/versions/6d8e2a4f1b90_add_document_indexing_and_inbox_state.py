"""add document indexing and inbox state

Revision ID: 6d8e2a4f1b90
Revises: 4c2f6a1d9b7e
Create Date: 2026-05-21 18:10:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "6d8e2a4f1b90"
down_revision: Union[str, Sequence[str], None] = "4c2f6a1d9b7e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "documents",
        sa.Column("indexing_status", sa.String(), nullable=False, server_default="not_uploaded"),
        schema="business",
    )
    op.add_column(
        "documents",
        sa.Column("indexed_at", sa.DateTime(timezone=True), nullable=True),
        schema="business",
    )
    op.add_column(
        "documents",
        sa.Column("indexing_error", sa.String(), nullable=True),
        schema="business",
    )
    op.add_column(
        "documents",
        sa.Column("current_file_id", sa.String(), nullable=True),
        schema="business",
    )
    op.add_column(
        "documents",
        sa.Column("current_file_version", sa.Integer(), nullable=False, server_default="0"),
        schema="business",
    )
    op.create_index(
        "ix_business_documents_current_file_id",
        "documents",
        ["current_file_id"],
        schema="business",
    )
    op.create_foreign_key(
        "fk_business_documents_current_file_id_files",
        "documents",
        "files",
        ["current_file_id"],
        ["id"],
        source_schema="business",
        referent_schema="files",
        ondelete="SET NULL",
    )
    op.alter_column("documents", "indexing_status", server_default=None, schema="business")
    op.alter_column("documents", "current_file_version", server_default=None, schema="business")

    op.create_table(
        "document_indexing_jobs",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("business_id", sa.String(), nullable=False),
        sa.Column("document_id", sa.String(), nullable=False),
        sa.Column("file_id", sa.String(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("claimed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["business_id"], ["core.businesses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["document_id"], ["business.documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["file_id"], ["files.files.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        schema="business",
    )
    op.create_index(
        "ix_business_document_indexing_jobs_business_id",
        "document_indexing_jobs",
        ["business_id"],
        schema="business",
    )
    op.create_index(
        "ix_business_document_indexing_jobs_document_id",
        "document_indexing_jobs",
        ["document_id"],
        schema="business",
    )
    op.create_index(
        "ix_business_document_indexing_jobs_file_id",
        "document_indexing_jobs",
        ["file_id"],
        schema="business",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        "ix_business_document_indexing_jobs_file_id",
        table_name="document_indexing_jobs",
        schema="business",
    )
    op.drop_index(
        "ix_business_document_indexing_jobs_document_id",
        table_name="document_indexing_jobs",
        schema="business",
    )
    op.drop_index(
        "ix_business_document_indexing_jobs_business_id",
        table_name="document_indexing_jobs",
        schema="business",
    )
    op.drop_table("document_indexing_jobs", schema="business")
    op.drop_constraint(
        "fk_business_documents_current_file_id_files",
        "documents",
        schema="business",
        type_="foreignkey",
    )
    op.drop_index("ix_business_documents_current_file_id", table_name="documents", schema="business")
    op.drop_column("documents", "current_file_version", schema="business")
    op.drop_column("documents", "current_file_id", schema="business")
    op.drop_column("documents", "indexing_error", schema="business")
    op.drop_column("documents", "indexed_at", schema="business")
    op.drop_column("documents", "indexing_status", schema="business")

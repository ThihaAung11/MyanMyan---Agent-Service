from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from src.infrastructure.database.base import TimestampedBase
from src.infrastructure.database.types import VectorType


class BusinessItemORM(TimestampedBase):
    __tablename__ = "business_items"
    __table_args__ = {"schema": "business"}

    id: Mapped[str] = mapped_column(String, primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("core.businesses.id", ondelete="CASCADE"),
        index=True,
    )
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str | None] = mapped_column(String, nullable=True)
    price: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(String, nullable=False)
    item_type: Mapped[str] = mapped_column(String, nullable=False, default="other")
    availability_mode: Mapped[str] = mapped_column(String, nullable=False, default="ask_shop")
    requires_owner_confirmation: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
    )
    options_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class FaqEntryORM(TimestampedBase):
    __tablename__ = "faq_entries"
    __table_args__ = {"schema": "business"}

    id: Mapped[str] = mapped_column(String, primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("core.businesses.id", ondelete="CASCADE"),
        index=True,
    )
    question: Mapped[str] = mapped_column(String, nullable=False)
    answer: Mapped[str] = mapped_column(String, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class DocumentORM(TimestampedBase):
    __tablename__ = "documents"
    __table_args__ = {"schema": "business"}

    id: Mapped[str] = mapped_column(String, primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("core.businesses.id", ondelete="CASCADE"),
        index=True,
    )
    title: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str | None] = mapped_column(String, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    indexing_status: Mapped[str] = mapped_column(String, nullable=False, default="not_uploaded")
    indexed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    indexing_error: Mapped[str | None] = mapped_column(String, nullable=True)
    current_file_id: Mapped[str | None] = mapped_column(
        ForeignKey("files.files.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    current_file_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class DocumentIndexingJobORM(TimestampedBase):
    __tablename__ = "document_indexing_jobs"
    __table_args__ = {"schema": "business"}

    id: Mapped[str] = mapped_column(String, primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("core.businesses.id", ondelete="CASCADE"),
        index=True,
    )
    document_id: Mapped[str] = mapped_column(
        ForeignKey("business.documents.id", ondelete="CASCADE"),
        index=True,
    )
    file_id: Mapped[str] = mapped_column(
        ForeignKey("files.files.id", ondelete="CASCADE"),
        index=True,
    )
    status: Mapped[str] = mapped_column(String, nullable=False, default="pending")
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error: Mapped[str | None] = mapped_column(String, nullable=True)


class KnowledgeChunkORM(TimestampedBase):
    __tablename__ = "knowledge_chunks"
    __table_args__ = {"schema": "business"}

    id: Mapped[str] = mapped_column(String, primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("core.businesses.id", ondelete="CASCADE"),
        index=True,
    )
    source_type: Mapped[str] = mapped_column(String, nullable=False, index=True)
    source_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    source_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    title: Mapped[str | None] = mapped_column(String, nullable=True)
    content: Mapped[str] = mapped_column(String, nullable=False)
    content_hash: Mapped[str] = mapped_column(String, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(VectorType(1536), nullable=False)
    embedding_json: Mapped[list[float]] = mapped_column(JSON, nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String, nullable=False, default="active")


class AgentSettingsORM(TimestampedBase):
    __tablename__ = "agent_settings"
    __table_args__ = (
        UniqueConstraint("business_id", name="uq_agent_settings_business_id"),
        UniqueConstraint("public_slug", name="uq_agent_settings_public_slug"),
        {"schema": "business"},
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("core.businesses.id", ondelete="CASCADE"),
        index=True,
    )
    status: Mapped[str] = mapped_column(String, nullable=False, default="paused")
    public_slug: Mapped[str] = mapped_column(String, nullable=False, index=True)
    greeting_message: Mapped[str] = mapped_column(String, nullable=False)
    fallback_message: Mapped[str] = mapped_column(String, nullable=False)
    handoff_message: Mapped[str] = mapped_column(String, nullable=False)
    default_language: Mapped[str] = mapped_column(String, nullable=False)

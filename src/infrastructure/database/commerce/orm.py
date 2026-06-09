from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, JSON, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from src.infrastructure.database.base import TimestampedBase


class CustomerORM(TimestampedBase):
    __tablename__ = "customers"
    __table_args__ = {"schema": "commerce"}

    id: Mapped[str] = mapped_column(String, primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("core.businesses.id", ondelete="CASCADE"),
        index=True,
    )
    display_name: Mapped[str | None] = mapped_column(String, nullable=True)
    email: Mapped[str | None] = mapped_column(String, nullable=True)
    phone: Mapped[str | None] = mapped_column(String, nullable=True)


class CustomerChannelIdentityORM(TimestampedBase):
    __tablename__ = "customer_channel_identities"
    __table_args__ = (
        UniqueConstraint(
            "channel",
            "external_user_id",
            name="uq_customer_channel_identity",
        ),
        {"schema": "commerce"},
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    customer_id: Mapped[str] = mapped_column(
        ForeignKey("commerce.customers.id", ondelete="CASCADE"),
        index=True,
    )
    channel: Mapped[str] = mapped_column(String, nullable=False)
    external_user_id: Mapped[str] = mapped_column(String, nullable=False)


class CustomerSessionORM(TimestampedBase):
    __tablename__ = "customer_sessions"
    __table_args__ = (
        UniqueConstraint(
            "business_id",
            "anonymous_id",
            name="uq_customer_sessions_business_anonymous",
        ),
        {"schema": "commerce"},
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("core.businesses.id", ondelete="CASCADE"),
        index=True,
    )
    customer_id: Mapped[str] = mapped_column(
        ForeignKey("commerce.customers.id", ondelete="CASCADE"),
        index=True,
    )
    channel: Mapped[str] = mapped_column(String, nullable=False, default="web")
    anonymous_id: Mapped[str] = mapped_column(String, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String, nullable=False, default="active")


class MessageThreadORM(TimestampedBase):
    __tablename__ = "message_threads"
    __table_args__ = (
        UniqueConstraint(
            "business_id",
            "customer_session_id",
            name="uq_message_threads_business_session",
        ),
        {"schema": "commerce"},
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("core.businesses.id", ondelete="CASCADE"),
        index=True,
    )
    customer_id: Mapped[str] = mapped_column(
        ForeignKey("commerce.customers.id", ondelete="CASCADE"),
        index=True,
    )
    customer_session_id: Mapped[str] = mapped_column(
        ForeignKey("commerce.customer_sessions.id", ondelete="CASCADE"),
        index=True,
    )
    status: Mapped[str] = mapped_column(String, nullable=False, default="open")
    agent_mode: Mapped[str] = mapped_column(String, nullable=False, default="active")


class MessageORM(TimestampedBase):
    __tablename__ = "messages"
    __table_args__ = {"schema": "commerce"}

    id: Mapped[str] = mapped_column(String, primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("core.businesses.id", ondelete="CASCADE"),
        index=True,
    )
    thread_id: Mapped[str] = mapped_column(
        ForeignKey("commerce.message_threads.id", ondelete="CASCADE"),
        index=True,
    )
    sender_type: Mapped[str] = mapped_column(String, nullable=False)
    body: Mapped[str] = mapped_column(String, nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class MessageProcessingJobORM(TimestampedBase):
    __tablename__ = "message_processing_jobs"
    __table_args__ = {"schema": "commerce"}

    id: Mapped[str] = mapped_column(String, primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("core.businesses.id", ondelete="CASCADE"),
        index=True,
    )
    thread_id: Mapped[str] = mapped_column(
        ForeignKey("commerce.message_threads.id", ondelete="CASCADE"),
        index=True,
    )
    message_id: Mapped[str | None] = mapped_column(
        ForeignKey("commerce.messages.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    job_type: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False, default="pending")
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    error: Mapped[str | None] = mapped_column(String, nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class ThreadSummaryORM(TimestampedBase):
    __tablename__ = "thread_summaries"
    __table_args__ = {"schema": "commerce"}

    id: Mapped[str] = mapped_column(String, primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("core.businesses.id", ondelete="CASCADE"),
        index=True,
    )
    thread_id: Mapped[str] = mapped_column(
        ForeignKey("commerce.message_threads.id", ondelete="CASCADE"),
        index=True,
    )
    summary: Mapped[str] = mapped_column(String, nullable=False)
    generated_by: Mapped[str] = mapped_column(String, nullable=False, default="system")
    metadata_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class SuggestedReplyORM(TimestampedBase):
    __tablename__ = "suggested_replies"
    __table_args__ = {"schema": "commerce"}

    id: Mapped[str] = mapped_column(String, primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("core.businesses.id", ondelete="CASCADE"),
        index=True,
    )
    thread_id: Mapped[str] = mapped_column(
        ForeignKey("commerce.message_threads.id", ondelete="CASCADE"),
        index=True,
    )
    body: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False, default="draft")
    generated_by: Mapped[str] = mapped_column(String, nullable=False, default="system")
    metadata_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)


class DraftOrderORM(TimestampedBase):
    __tablename__ = "draft_orders"
    __table_args__ = {"schema": "commerce"}

    id: Mapped[str] = mapped_column(String, primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("core.businesses.id", ondelete="CASCADE"),
        index=True,
    )
    customer_id: Mapped[str] = mapped_column(
        ForeignKey("commerce.customers.id", ondelete="CASCADE"),
        index=True,
    )
    thread_id: Mapped[str | None] = mapped_column(
        ForeignKey("commerce.message_threads.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(String, nullable=False)
    currency: Mapped[str] = mapped_column(String, nullable=False)
    subtotal: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    tax_total: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    grand_total: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    created_by_type: Mapped[str] = mapped_column(String, nullable=False)
    created_by_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("core.users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    customer_note: Mapped[str | None] = mapped_column(String, nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(String, nullable=True)
    rejected_by_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("core.users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    rejected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DraftOrderItemORM(TimestampedBase):
    __tablename__ = "draft_order_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_draft_order_items_quantity_positive"),
        {"schema": "commerce"},
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    draft_order_id: Mapped[str] = mapped_column(
        ForeignKey("commerce.draft_orders.id", ondelete="CASCADE"),
        index=True,
    )
    item_id: Mapped[str | None] = mapped_column(
        ForeignKey("business.business_items.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    item_name: Mapped[str] = mapped_column(String, nullable=False)
    unit_price: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    quantity: Mapped[float] = mapped_column(Numeric(12, 3), nullable=False)
    line_total: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    note: Mapped[str | None] = mapped_column(String, nullable=True)


class OrderORM(TimestampedBase):
    __tablename__ = "orders"
    __table_args__ = {"schema": "commerce"}

    id: Mapped[str] = mapped_column(String, primary_key=True)
    business_id: Mapped[str] = mapped_column(
        ForeignKey("core.businesses.id", ondelete="CASCADE"),
        index=True,
    )
    customer_id: Mapped[str] = mapped_column(
        ForeignKey("commerce.customers.id", ondelete="CASCADE"),
        index=True,
    )
    draft_order_id: Mapped[str | None] = mapped_column(
        ForeignKey("commerce.draft_orders.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(String, nullable=False)
    currency: Mapped[str] = mapped_column(String, nullable=False)
    subtotal: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    tax_total: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    grand_total: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    confirmed_by_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("core.users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    confirmed_at: Mapped[str | None] = mapped_column(String, nullable=True)


class OrderItemORM(TimestampedBase):
    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_order_items_quantity_positive"),
        {"schema": "commerce"},
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    order_id: Mapped[str] = mapped_column(
        ForeignKey("commerce.orders.id", ondelete="CASCADE"),
        index=True,
    )
    item_id: Mapped[str | None] = mapped_column(
        ForeignKey("business.business_items.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    item_name: Mapped[str] = mapped_column(String, nullable=False)
    unit_price: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    quantity: Mapped[float] = mapped_column(Numeric(12, 3), nullable=False)
    line_total: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    note: Mapped[str | None] = mapped_column(String, nullable=True)

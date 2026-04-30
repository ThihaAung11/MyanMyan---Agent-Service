from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String, UniqueConstraint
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

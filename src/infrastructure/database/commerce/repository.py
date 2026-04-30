from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.commerce.orm import (
    DraftOrderItemORM,
    DraftOrderORM,
    OrderItemORM,
    OrderORM,
)


class CommerceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_draft_order(
        self,
        draft_order: DraftOrderORM,
        draft_items: list[DraftOrderItemORM],
    ) -> DraftOrderORM:
        self.session.add(draft_order)
        await self.session.flush()
        for item in draft_items:
            item.draft_order_id = draft_order.id
            self.session.add(item)
        await self.session.flush()
        return draft_order

    async def get_draft_order(self, draft_order_id: str) -> DraftOrderORM | None:
        result = await self.session.execute(
            select(DraftOrderORM).where(DraftOrderORM.id == draft_order_id)
        )
        return result.scalar_one_or_none()

    async def confirm_draft_order(
        self,
        draft_order_id: str,
        confirmed_by_user_id: str | None = None,
    ) -> OrderORM | None:
        draft_order = await self.get_draft_order(draft_order_id)
        if draft_order is None:
            return None

        result = await self.session.execute(
            select(DraftOrderItemORM).where(DraftOrderItemORM.draft_order_id == draft_order_id)
        )
        draft_items = list(result.scalars().all())

        order = OrderORM(
            id=f"ord-{draft_order.id}",
            business_id=draft_order.business_id,
            customer_id=draft_order.customer_id,
            draft_order_id=draft_order.id,
            status="confirmed",
            currency=draft_order.currency,
            subtotal=draft_order.subtotal,
            tax_total=draft_order.tax_total,
            grand_total=draft_order.grand_total,
            confirmed_by_user_id=confirmed_by_user_id,
            confirmed_at=None,
        )
        self.session.add(order)
        await self.session.flush()

        for draft_item in draft_items:
            self.session.add(
                OrderItemORM(
                    id=f"oi-{draft_item.id}",
                    order_id=order.id,
                    item_id=draft_item.item_id,
                    item_name=draft_item.item_name,
                    unit_price=draft_item.unit_price,
                    quantity=draft_item.quantity,
                    line_total=draft_item.line_total,
                    note=draft_item.note,
                )
            )

        draft_order.status = "confirmed"
        await self.session.flush()
        return order

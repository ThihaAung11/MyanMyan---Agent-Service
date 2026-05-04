from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.business.orm import BusinessItemORM, DocumentORM


class BusinessRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_item(self, item: BusinessItemORM) -> BusinessItemORM:
        self.session.add(item)
        await self.session.flush()
        return item

    async def create_item_for_business(
        self,
        *,
        item_id: str,
        business_id: str,
        name: str,
        description: str | None,
        price: float | None,
        currency: str | None,
        status: str,
    ) -> BusinessItemORM:
        return await self.create_item(
            BusinessItemORM(
                id=item_id,
                business_id=business_id,
                name=name,
                description=description,
                price=price,
                currency=currency,
                status=status,
            )
        )

    async def list_items(
        self,
        business_id: str,
        *,
        limit: int = 20,
        offset: int = 0,
    ) -> list[BusinessItemORM]:
        result = await self.session.execute(
            select(BusinessItemORM)
            .where(BusinessItemORM.business_id == business_id)
            .order_by(BusinessItemORM.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def count_items(self, business_id: str) -> int:
        result = await self.session.execute(
            select(func.count()).select_from(BusinessItemORM).where(
                BusinessItemORM.business_id == business_id
            )
        )
        return int(result.scalar_one())

    async def get_item(self, business_id: str, item_id: str) -> BusinessItemORM | None:
        result = await self.session.execute(
            select(BusinessItemORM)
            .where(
                BusinessItemORM.business_id == business_id,
                BusinessItemORM.id == item_id,
            )
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def update_item(
        self,
        item: BusinessItemORM,
        *,
        name: str | None = None,
        description: str | None = None,
        price: float | None = None,
        currency: str | None = None,
        status: str | None = None,
    ) -> BusinessItemORM:
        if name is not None:
            item.name = name
        if description is not None:
            item.description = description
        if price is not None:
            item.price = price
        if currency is not None:
            item.currency = currency
        if status is not None:
            item.status = status
        await self.session.flush()
        return item

    async def delete_item(self, business_id: str, item_id: str) -> None:
        await self.session.execute(
            delete(BusinessItemORM).where(
                BusinessItemORM.business_id == business_id,
                BusinessItemORM.id == item_id,
            )
        )
        await self.session.flush()

    async def create_document(self, document: DocumentORM) -> DocumentORM:
        self.session.add(document)
        await self.session.flush()
        return document

    async def list_documents(self, business_id: str) -> list[DocumentORM]:
        result = await self.session.execute(
            select(DocumentORM).where(DocumentORM.business_id == business_id)
        )
        return list(result.scalars().all())

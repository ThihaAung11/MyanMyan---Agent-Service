from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.business.orm import BusinessItemORM, DocumentORM


class BusinessRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_item(self, item: BusinessItemORM) -> BusinessItemORM:
        self.session.add(item)
        await self.session.flush()
        return item

    async def list_items(self, business_id: str) -> list[BusinessItemORM]:
        result = await self.session.execute(
            select(BusinessItemORM).where(BusinessItemORM.business_id == business_id)
        )
        return list(result.scalars().all())

    async def create_document(self, document: DocumentORM) -> DocumentORM:
        self.session.add(document)
        await self.session.flush()
        return document

    async def list_documents(self, business_id: str) -> list[DocumentORM]:
        result = await self.session.execute(
            select(DocumentORM).where(DocumentORM.business_id == business_id)
        )
        return list(result.scalars().all())

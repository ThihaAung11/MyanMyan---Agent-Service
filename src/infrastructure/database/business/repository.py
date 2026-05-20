from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.business.orm import (
    AgentSettingsORM,
    BusinessItemORM,
    DocumentORM,
    FaqEntryORM,
)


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
        item_type: str,
        availability_mode: str,
        requires_owner_confirmation: bool,
        options_json: dict,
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
                item_type=item_type,
                availability_mode=availability_mode,
                requires_owner_confirmation=requires_owner_confirmation,
                options_json=options_json,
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
        item_type: str | None = None,
        availability_mode: str | None = None,
        requires_owner_confirmation: bool | None = None,
        options_json: dict | None = None,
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
        if item_type is not None:
            item.item_type = item_type
        if availability_mode is not None:
            item.availability_mode = availability_mode
        if requires_owner_confirmation is not None:
            item.requires_owner_confirmation = requires_owner_confirmation
        if options_json is not None:
            item.options_json = options_json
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

    async def create_quick_answer_for_business(
        self,
        *,
        quick_answer_id: str,
        business_id: str,
        question: str,
        answer: str,
        sort_order: int,
        is_active: bool,
    ) -> FaqEntryORM:
        quick_answer = FaqEntryORM(
            id=quick_answer_id,
            business_id=business_id,
            question=question,
            answer=answer,
            sort_order=sort_order,
            is_active=is_active,
        )
        self.session.add(quick_answer)
        await self.session.flush()
        return quick_answer

    async def list_quick_answers(
        self,
        business_id: str,
        *,
        is_active: bool | None,
        limit: int = 20,
        offset: int = 0,
    ) -> list[FaqEntryORM]:
        statement = select(FaqEntryORM).where(FaqEntryORM.business_id == business_id)
        if is_active is not None:
            statement = statement.where(FaqEntryORM.is_active == is_active)
        result = await self.session.execute(
            statement.order_by(FaqEntryORM.sort_order.asc(), FaqEntryORM.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def count_quick_answers(
        self,
        business_id: str,
        *,
        is_active: bool | None,
    ) -> int:
        statement = select(func.count()).select_from(FaqEntryORM).where(
            FaqEntryORM.business_id == business_id
        )
        if is_active is not None:
            statement = statement.where(FaqEntryORM.is_active == is_active)
        result = await self.session.execute(statement)
        return int(result.scalar_one())

    async def list_active_quick_answers(self, business_id: str) -> list[FaqEntryORM]:
        result = await self.session.execute(
            select(FaqEntryORM).where(
                FaqEntryORM.business_id == business_id,
                FaqEntryORM.is_active.is_(True),
            )
        )
        return list(result.scalars().all())

    async def get_quick_answer(
        self,
        business_id: str,
        quick_answer_id: str,
    ) -> FaqEntryORM | None:
        result = await self.session.execute(
            select(FaqEntryORM)
            .where(
                FaqEntryORM.business_id == business_id,
                FaqEntryORM.id == quick_answer_id,
            )
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def update_quick_answer(
        self,
        quick_answer: FaqEntryORM,
        *,
        question: str | None = None,
        answer: str | None = None,
        sort_order: int | None = None,
        is_active: bool | None = None,
    ) -> FaqEntryORM:
        if question is not None:
            quick_answer.question = question
        if answer is not None:
            quick_answer.answer = answer
        if sort_order is not None:
            quick_answer.sort_order = sort_order
        if is_active is not None:
            quick_answer.is_active = is_active
        await self.session.flush()
        return quick_answer

    async def create_document(self, document: DocumentORM) -> DocumentORM:
        self.session.add(document)
        await self.session.flush()
        return document

    async def create_document_for_business(
        self,
        *,
        document_id: str,
        business_id: str,
        title: str,
        description: str | None,
        is_active: bool,
    ) -> DocumentORM:
        return await self.create_document(
            DocumentORM(
                id=document_id,
                business_id=business_id,
                title=title,
                description=description,
                is_active=is_active,
            )
        )

    async def get_document(
        self,
        business_id: str,
        document_id: str,
    ) -> DocumentORM | None:
        result = await self.session.execute(
            select(DocumentORM)
            .where(
                DocumentORM.business_id == business_id,
                DocumentORM.id == document_id,
            )
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def list_documents(self, business_id: str) -> list[DocumentORM]:
        result = await self.session.execute(
            select(DocumentORM).where(DocumentORM.business_id == business_id)
        )
        return list(result.scalars().all())

    async def create_agent_settings(
        self,
        *,
        settings_id: str,
        business_id: str,
        status: str,
        public_slug: str,
        greeting_message: str,
        fallback_message: str,
        handoff_message: str,
        default_language: str,
    ) -> AgentSettingsORM:
        settings = AgentSettingsORM(
            id=settings_id,
            business_id=business_id,
            status=status,
            public_slug=public_slug,
            greeting_message=greeting_message,
            fallback_message=fallback_message,
            handoff_message=handoff_message,
            default_language=default_language,
        )
        self.session.add(settings)
        await self.session.flush()
        return settings

    async def get_agent_settings(self, business_id: str) -> AgentSettingsORM | None:
        result = await self.session.execute(
            select(AgentSettingsORM)
            .where(AgentSettingsORM.business_id == business_id)
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def get_agent_settings_by_slug(self, public_slug: str) -> AgentSettingsORM | None:
        result = await self.session.execute(
            select(AgentSettingsORM)
            .where(AgentSettingsORM.public_slug == public_slug)
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def update_agent_settings(
        self,
        settings: AgentSettingsORM,
        *,
        status: str | None = None,
        greeting_message: str | None = None,
        fallback_message: str | None = None,
        handoff_message: str | None = None,
        default_language: str | None = None,
    ) -> AgentSettingsORM:
        if status is not None:
            settings.status = status
        if greeting_message is not None:
            settings.greeting_message = greeting_message
        if fallback_message is not None:
            settings.fallback_message = fallback_message
        if handoff_message is not None:
            settings.handoff_message = handoff_message
        if default_language is not None:
            settings.default_language = default_language
        await self.session.flush()
        return settings

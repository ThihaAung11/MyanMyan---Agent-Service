from uuid import uuid4

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.business.orm import (
    AgentSettingsORM,
    BusinessItemORM,
    DocumentIndexingJobORM,
    DocumentORM,
    FaqEntryORM,
    KnowledgeChunkORM,
)
from src.domains.knowledge.service import content_hash, cosine_similarity
from src.shared.time import utc_now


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
                indexing_status="not_uploaded",
                current_file_version=0,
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

    async def mark_document_source_uploaded(
        self,
        document: DocumentORM,
        *,
        file_id: str,
    ) -> DocumentORM:
        document.current_file_id = file_id
        document.current_file_version += 1
        document.indexing_status = "pending"
        document.indexing_error = None
        document.indexed_at = None
        await self.session.flush()
        return document

    async def create_document_indexing_job(
        self,
        *,
        job_id: str,
        business_id: str,
        document_id: str,
        file_id: str,
        max_attempts: int = 3,
    ) -> DocumentIndexingJobORM:
        job = DocumentIndexingJobORM(
            id=job_id,
            business_id=business_id,
            document_id=document_id,
            file_id=file_id,
            status="pending",
            attempt_count=0,
            max_attempts=max_attempts,
        )
        self.session.add(job)
        await self.session.flush()
        return job

    async def list_pending_document_indexing_jobs(
        self,
        *,
        limit: int,
    ) -> list[DocumentIndexingJobORM]:
        result = await self.session.execute(
            select(DocumentIndexingJobORM)
            .where(DocumentIndexingJobORM.status == "pending")
            .order_by(DocumentIndexingJobORM.created_at.asc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def mark_document_indexing_started(
        self,
        job: DocumentIndexingJobORM,
        document: DocumentORM | None,
    ) -> None:
        now = utc_now()
        job.status = "indexing"
        job.claimed_at = now
        job.attempt_count += 1
        job.error = None
        if document is not None:
            document.indexing_status = "indexing"
            document.indexing_error = None
        await self.session.flush()

    async def mark_document_indexed(
        self,
        job: DocumentIndexingJobORM,
        document: DocumentORM,
    ) -> None:
        now = utc_now()
        job.status = "indexed"
        job.completed_at = now
        job.error = None
        document.indexing_status = "indexed"
        document.indexed_at = now
        document.indexing_error = None
        await self.session.flush()

    async def mark_document_indexing_failed(
        self,
        job: DocumentIndexingJobORM,
        document: DocumentORM | None,
        *,
        error: str,
    ) -> None:
        if job.attempt_count < job.max_attempts:
            job.status = "pending"
            if document is not None:
                document.indexing_status = "pending"
                document.indexing_error = None
        else:
            job.status = "failed"
            job.completed_at = utc_now()
            if document is not None:
                document.indexing_status = "failed"
                document.indexing_error = error
        job.error = error
        await self.session.flush()

    async def replace_knowledge_chunks(
        self,
        *,
        business_id: str,
        source_type: str,
        source_id: str,
        source_version: int,
        chunks: list[dict],
    ) -> list[KnowledgeChunkORM]:
        existing = await self.session.execute(
            select(KnowledgeChunkORM).where(
                KnowledgeChunkORM.business_id == business_id,
                KnowledgeChunkORM.source_type == source_type,
                KnowledgeChunkORM.source_id == source_id,
                KnowledgeChunkORM.status == "active",
            )
        )
        for chunk in existing.scalars().all():
            chunk.status = "inactive"

        created: list[KnowledgeChunkORM] = []
        for index, chunk in enumerate(chunks):
            embedding = list(chunk["embedding"])
            row = KnowledgeChunkORM(
                id=chunk.get("id") or chunk.get("chunk_id") or str(uuid4()),
                business_id=business_id,
                source_type=source_type,
                source_id=source_id,
                source_version=source_version,
                chunk_index=index,
                title=chunk.get("title"),
                content=chunk["content"],
                content_hash=content_hash(chunk["content"]),
                embedding=embedding,
                embedding_json=embedding,
                metadata_json=chunk.get("metadata") or {},
                status="active",
            )
            self.session.add(row)
            created.append(row)
        await self.session.flush()
        return created

    async def deactivate_knowledge_chunks(
        self,
        *,
        business_id: str,
        source_type: str,
        source_id: str,
    ) -> None:
        result = await self.session.execute(
            select(KnowledgeChunkORM).where(
                KnowledgeChunkORM.business_id == business_id,
                KnowledgeChunkORM.source_type == source_type,
                KnowledgeChunkORM.source_id == source_id,
                KnowledgeChunkORM.status == "active",
            )
        )
        for chunk in result.scalars().all():
            chunk.status = "inactive"
        await self.session.flush()

    async def search_knowledge_chunks(
        self,
        *,
        business_id: str,
        query_embedding: list[float],
        top_k: int,
        min_similarity: float,
        source_types: set[str] | None = None,
    ) -> list[tuple[KnowledgeChunkORM, float]]:
        statement = select(KnowledgeChunkORM).where(
            KnowledgeChunkORM.business_id == business_id,
            KnowledgeChunkORM.status == "active",
        )
        if source_types is not None:
            statement = statement.where(KnowledgeChunkORM.source_type.in_(source_types))
        result = await self.session.execute(statement)
        scored = [
            (chunk, cosine_similarity(query_embedding, chunk.embedding_json))
            for chunk in result.scalars().all()
        ]
        filtered = [item for item in scored if item[1] >= min_similarity]
        return sorted(filtered, key=lambda item: item[1], reverse=True)[:top_k]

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

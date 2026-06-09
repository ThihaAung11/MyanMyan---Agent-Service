from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.commerce.orm import (
    CustomerORM,
    CustomerSessionORM,
    DraftOrderItemORM,
    DraftOrderORM,
    MessageProcessingJobORM,
    MessageORM,
    MessageThreadORM,
    OrderItemORM,
    OrderORM,
    SuggestedReplyORM,
    ThreadSummaryORM,
)
from src.shared.time import utc_now


class CommerceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_anonymous_customer(
        self,
        *,
        customer_id: str,
        business_id: str,
    ) -> CustomerORM:
        customer = CustomerORM(
            id=customer_id,
            business_id=business_id,
            display_name=None,
            email=None,
            phone=None,
        )
        self.session.add(customer)
        await self.session.flush()
        return customer

    async def update_customer(
        self,
        customer: CustomerORM,
        *,
        display_name: str | None = None,
        email: str | None = None,
        phone: str | None = None,
    ) -> CustomerORM:
        if display_name is not None:
            customer.display_name = display_name
        if email is not None:
            customer.email = email
        if phone is not None:
            customer.phone = phone
        await self.session.flush()
        return customer

    async def get_customer(self, customer_id: str) -> CustomerORM | None:
        result = await self.session.execute(
            select(CustomerORM).where(CustomerORM.id == customer_id).limit(1)
        )
        return result.scalar_one_or_none()

    async def create_customer_session(
        self,
        *,
        session_id: str,
        business_id: str,
        customer_id: str,
        anonymous_id: str,
    ) -> CustomerSessionORM:
        session = CustomerSessionORM(
            id=session_id,
            business_id=business_id,
            customer_id=customer_id,
            channel="web",
            anonymous_id=anonymous_id,
            status="active",
        )
        self.session.add(session)
        await self.session.flush()
        return session

    async def get_customer_session_by_anonymous_id(
        self,
        *,
        business_id: str,
        anonymous_id: str,
    ) -> CustomerSessionORM | None:
        result = await self.session.execute(
            select(CustomerSessionORM)
            .where(
                CustomerSessionORM.business_id == business_id,
                CustomerSessionORM.anonymous_id == anonymous_id,
                CustomerSessionORM.status == "active",
            )
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def create_message_thread(
        self,
        *,
        thread_id: str,
        business_id: str,
        customer_id: str,
        customer_session_id: str,
    ) -> MessageThreadORM:
        thread = MessageThreadORM(
            id=thread_id,
            business_id=business_id,
            customer_id=customer_id,
            customer_session_id=customer_session_id,
            status="open",
            agent_mode="active",
        )
        self.session.add(thread)
        await self.session.flush()
        return thread

    async def get_thread(
        self,
        *,
        business_id: str,
        thread_id: str,
    ) -> MessageThreadORM | None:
        result = await self.session.execute(
            select(MessageThreadORM)
            .where(
                MessageThreadORM.business_id == business_id,
                MessageThreadORM.id == thread_id,
            )
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def get_thread_for_session(
        self,
        *,
        business_id: str,
        customer_session_id: str,
    ) -> MessageThreadORM | None:
        result = await self.session.execute(
            select(MessageThreadORM)
            .where(
                MessageThreadORM.business_id == business_id,
                MessageThreadORM.customer_session_id == customer_session_id,
            )
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def create_message(
        self,
        *,
        message_id: str,
        business_id: str,
        thread_id: str,
        sender_type: str,
        body: str,
        metadata_json: dict,
    ) -> MessageORM:
        message = MessageORM(
            id=message_id,
            business_id=business_id,
            thread_id=thread_id,
            sender_type=sender_type,
            body=body,
            metadata_json=metadata_json,
        )
        self.session.add(message)
        await self.session.flush()
        return message

    async def create_message_processing_job(
        self,
        *,
        job_id: str,
        business_id: str,
        thread_id: str,
        message_id: str | None,
        job_type: str,
        metadata_json: dict | None = None,
    ) -> MessageProcessingJobORM:
        job = MessageProcessingJobORM(
            id=job_id,
            business_id=business_id,
            thread_id=thread_id,
            message_id=message_id,
            job_type=job_type,
            status="pending",
            attempt_count=0,
            max_attempts=3,
            metadata_json=metadata_json or {},
        )
        self.session.add(job)
        await self.session.flush()
        return job

    async def list_pending_message_processing_jobs(
        self,
        *,
        limit: int,
    ) -> list[MessageProcessingJobORM]:
        result = await self.session.execute(
            select(MessageProcessingJobORM)
            .where(MessageProcessingJobORM.status == "pending")
            .order_by(MessageProcessingJobORM.created_at.asc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def mark_message_processing_job_started(
        self,
        job: MessageProcessingJobORM,
    ) -> MessageProcessingJobORM:
        job.status = "processing"
        job.attempt_count += 1
        job.error = None
        await self.session.flush()
        return job

    async def mark_message_processing_job_completed(
        self,
        job: MessageProcessingJobORM,
    ) -> MessageProcessingJobORM:
        job.status = "completed"
        job.error = None
        await self.session.flush()
        return job

    async def mark_message_processing_job_failed(
        self,
        job: MessageProcessingJobORM,
        *,
        error: str,
    ) -> MessageProcessingJobORM:
        if job.attempt_count < job.max_attempts:
            job.status = "pending"
        else:
            job.status = "failed"
        job.error = error
        await self.session.flush()
        return job

    async def update_thread_state(
        self,
        thread: MessageThreadORM,
        *,
        status: str | None = None,
        agent_mode: str | None = None,
    ) -> MessageThreadORM:
        if status is not None:
            thread.status = status
        if agent_mode is not None:
            thread.agent_mode = agent_mode
        await self.session.flush()
        return thread

    async def list_thread_messages(self, thread_id: str) -> list[MessageORM]:
        result = await self.session.execute(
            select(MessageORM)
            .where(MessageORM.thread_id == thread_id)
            .order_by(MessageORM.created_at.asc())
        )
        return list(result.scalars().all())

    async def create_thread_summary(
        self,
        *,
        summary_id: str,
        business_id: str,
        thread_id: str,
        summary: str,
        generated_by: str,
        metadata_json: dict | None = None,
    ) -> ThreadSummaryORM:
        row = ThreadSummaryORM(
            id=summary_id,
            business_id=business_id,
            thread_id=thread_id,
            summary=summary,
            generated_by=generated_by,
            metadata_json=metadata_json or {},
        )
        self.session.add(row)
        await self.session.flush()
        return row

    async def create_suggested_reply(
        self,
        *,
        suggested_reply_id: str,
        business_id: str,
        thread_id: str,
        body: str,
        generated_by: str,
        metadata_json: dict | None = None,
    ) -> SuggestedReplyORM:
        row = SuggestedReplyORM(
            id=suggested_reply_id,
            business_id=business_id,
            thread_id=thread_id,
            body=body,
            status="draft",
            generated_by=generated_by,
            metadata_json=metadata_json or {},
        )
        self.session.add(row)
        await self.session.flush()
        return row

    async def list_threads(
        self,
        business_id: str,
        *,
        status_filter: str | None,
        sort: str,
        limit: int,
        offset: int,
    ) -> list[tuple[MessageThreadORM, CustomerORM, MessageORM | None, object | None]]:
        last_message_at = (
            select(
                MessageORM.thread_id.label("thread_id"),
                func.max(MessageORM.created_at).label("last_message_at"),
            )
            .where(MessageORM.business_id == business_id)
            .group_by(MessageORM.thread_id)
            .subquery()
        )
        statement = (
            select(MessageThreadORM, CustomerORM, MessageORM, last_message_at.c.last_message_at)
            .join(CustomerORM, CustomerORM.id == MessageThreadORM.customer_id)
            .outerjoin(
                last_message_at,
                last_message_at.c.thread_id == MessageThreadORM.id,
            )
            .outerjoin(
                MessageORM,
                (MessageORM.thread_id == MessageThreadORM.id)
                & (MessageORM.created_at == last_message_at.c.last_message_at),
            )
            .where(MessageThreadORM.business_id == business_id)
        )
        if status_filter is not None:
            statement = statement.where(MessageThreadORM.status == status_filter)
        if sort == "needs_staff":
            priority = case(
                (MessageThreadORM.status == "waiting_for_staff", 0),
                (MessageThreadORM.status == "open", 1),
                else_=2,
            )
            statement = statement.order_by(
                priority.asc(),
                last_message_at.c.last_message_at.desc().nullslast(),
                MessageThreadORM.created_at.desc(),
            )
        else:
            statement = statement.order_by(
                last_message_at.c.last_message_at.desc().nullslast(),
                MessageThreadORM.created_at.desc(),
            )
        result = await self.session.execute(statement.limit(limit).offset(offset))
        return list(result.all())

    async def count_threads(
        self,
        business_id: str,
        *,
        status_filter: str | None,
    ) -> int:
        statement = (
            select(func.count())
            .select_from(MessageThreadORM)
            .where(MessageThreadORM.business_id == business_id)
        )
        if status_filter is not None:
            statement = statement.where(MessageThreadORM.status == status_filter)
        result = await self.session.execute(statement)
        return int(result.scalar_one())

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

    async def get_business_draft_order(
        self,
        *,
        business_id: str,
        draft_order_id: str,
    ) -> DraftOrderORM | None:
        result = await self.session.execute(
            select(DraftOrderORM)
            .where(
                DraftOrderORM.business_id == business_id,
                DraftOrderORM.id == draft_order_id,
            )
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def list_draft_orders(
        self,
        business_id: str,
        *,
        status_filter: str | None,
        limit: int,
        offset: int,
    ) -> list[tuple[DraftOrderORM, CustomerORM]]:
        statement = (
            select(DraftOrderORM, CustomerORM)
            .join(CustomerORM, CustomerORM.id == DraftOrderORM.customer_id)
            .where(DraftOrderORM.business_id == business_id)
        )
        if status_filter is not None:
            statement = statement.where(DraftOrderORM.status == status_filter)
        result = await self.session.execute(
            statement.order_by(DraftOrderORM.created_at.desc()).limit(limit).offset(offset)
        )
        return list(result.all())

    async def count_draft_orders(
        self,
        business_id: str,
        *,
        status_filter: str | None,
    ) -> int:
        statement = (
            select(func.count())
            .select_from(DraftOrderORM)
            .where(DraftOrderORM.business_id == business_id)
        )
        if status_filter is not None:
            statement = statement.where(DraftOrderORM.status == status_filter)
        result = await self.session.execute(statement)
        return int(result.scalar_one())

    async def list_customer_draft_orders(
        self,
        *,
        business_id: str,
        customer_id: str,
        limit: int = 10,
    ) -> list[DraftOrderORM]:
        result = await self.session.execute(
            select(DraftOrderORM)
            .where(
                DraftOrderORM.business_id == business_id,
                DraftOrderORM.customer_id == customer_id,
            )
            .order_by(DraftOrderORM.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_customer_orders(
        self,
        *,
        business_id: str,
        customer_id: str,
        limit: int = 10,
    ) -> list[OrderORM]:
        result = await self.session.execute(
            select(OrderORM)
            .where(
                OrderORM.business_id == business_id,
                OrderORM.customer_id == customer_id,
            )
            .order_by(OrderORM.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def list_draft_order_items(self, draft_order_id: str) -> list[DraftOrderItemORM]:
        result = await self.session.execute(
            select(DraftOrderItemORM)
            .where(DraftOrderItemORM.draft_order_id == draft_order_id)
            .order_by(DraftOrderItemORM.created_at.asc())
        )
        return list(result.scalars().all())

    async def reject_draft_order(
        self,
        draft_order: DraftOrderORM,
        *,
        rejected_by_user_id: str,
        reason: str | None,
    ) -> DraftOrderORM:
        draft_order.status = "rejected"
        draft_order.rejection_reason = reason
        draft_order.rejected_by_user_id = rejected_by_user_id
        draft_order.rejected_at = utc_now()
        await self.session.flush()
        return draft_order

    async def confirm_draft_order(
        self,
        draft_order_id: str,
        confirmed_by_user_id: str | None = None,
    ) -> OrderORM | None:
        draft_order = await self.get_draft_order(draft_order_id)
        if draft_order is None:
            return None
        if draft_order.status != "pending_review":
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
            confirmed_at=utc_now().isoformat(),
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

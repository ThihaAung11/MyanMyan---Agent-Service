from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.dependencies import get_current_principal
from apps.api.pagination import get_pagination_params
from src.domains.customer.schemas import (
    InboxMessageCreateRequest,
    InboxThreadDetailResponse,
    InboxThreadListItemResponse,
    InboxThreadStateResponse,
    PublicMessageResponse,
    SuggestedReplyResponse,
    ThreadSummaryResponse,
)
from src.domains.customer.service import BusinessInboxService
from src.domains.identity.entities import AuthenticatedPrincipal
from src.infrastructure.database.commerce.repository import CommerceRepository
from src.infrastructure.database.core.repository import CoreRepository
from src.infrastructure.database.session import get_db_session
from src.shared.pagination import PaginatedResponse, PaginationParams


router = APIRouter()


def get_business_inbox_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> BusinessInboxService:
    return BusinessInboxService(
        core_repository=CoreRepository(session),
        commerce_repository=CommerceRepository(session),
    )


@router.get(
    "/{business_id}/inbox/threads",
    response_model=PaginatedResponse[InboxThreadListItemResponse],
)
async def list_inbox_threads(
    business_id: str,
    pagination: PaginationParams = Depends(get_pagination_params),
    status_filter: Annotated[str, Query(alias="status")] = "all",
    sort: str = "needs_staff",
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessInboxService = Depends(get_business_inbox_service),
) -> PaginatedResponse[InboxThreadListItemResponse]:
    return await service.list_threads(
        principal,
        business_id,
        pagination=pagination,
        status_filter=status_filter,
        sort=sort,
    )


@router.get(
    "/{business_id}/inbox/threads/{thread_id}",
    response_model=InboxThreadDetailResponse,
)
async def get_inbox_thread(
    business_id: str,
    thread_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessInboxService = Depends(get_business_inbox_service),
) -> InboxThreadDetailResponse:
    return await service.get_thread(principal, business_id, thread_id)


@router.post(
    "/{business_id}/inbox/threads/{thread_id}/messages",
    response_model=PublicMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_staff_message(
    business_id: str,
    thread_id: str,
    payload: InboxMessageCreateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessInboxService = Depends(get_business_inbox_service),
) -> PublicMessageResponse:
    return await service.create_staff_message(principal, business_id, thread_id, payload)


@router.post(
    "/{business_id}/inbox/threads/{thread_id}/resolve",
    response_model=InboxThreadStateResponse,
)
async def resolve_inbox_thread(
    business_id: str,
    thread_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessInboxService = Depends(get_business_inbox_service),
) -> InboxThreadStateResponse:
    return await service.resolve_thread(principal, business_id, thread_id)


@router.post(
    "/{business_id}/inbox/threads/{thread_id}/return-to-agent",
    response_model=InboxThreadStateResponse,
)
async def return_inbox_thread_to_agent(
    business_id: str,
    thread_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessInboxService = Depends(get_business_inbox_service),
) -> InboxThreadStateResponse:
    return await service.return_thread_to_agent(principal, business_id, thread_id)


@router.post(
    "/{business_id}/inbox/threads/{thread_id}/summary",
    response_model=ThreadSummaryResponse,
)
async def generate_inbox_thread_summary(
    business_id: str,
    thread_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessInboxService = Depends(get_business_inbox_service),
) -> ThreadSummaryResponse:
    return await service.generate_thread_summary(principal, business_id, thread_id)


@router.post(
    "/{business_id}/inbox/threads/{thread_id}/suggested-replies",
    response_model=SuggestedReplyResponse,
    status_code=status.HTTP_201_CREATED,
)
async def generate_inbox_thread_suggested_reply(
    business_id: str,
    thread_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessInboxService = Depends(get_business_inbox_service),
) -> SuggestedReplyResponse:
    return await service.generate_suggested_reply(principal, business_id, thread_id)

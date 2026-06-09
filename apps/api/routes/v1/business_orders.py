from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.dependencies import get_current_principal
from apps.api.pagination import get_pagination_params
from src.domains.commerce.schemas import (
    DraftOrderDetailResponse,
    DraftOrderRejectRequest,
    OrderResponse,
)
from src.domains.commerce.service import CommerceService
from src.domains.identity.entities import AuthenticatedPrincipal
from src.infrastructure.database.commerce.repository import CommerceRepository
from src.infrastructure.database.core.repository import CoreRepository
from src.infrastructure.database.session import get_db_session
from src.shared.pagination import PaginatedResponse, PaginationParams


router = APIRouter()


def get_commerce_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> CommerceService:
    return CommerceService(
        core_repository=CoreRepository(session),
        commerce_repository=CommerceRepository(session),
    )


@router.get(
    "/{business_id}/orders/drafts",
    response_model=PaginatedResponse[DraftOrderDetailResponse],
)
async def list_draft_orders(
    business_id: str,
    pagination: PaginationParams = Depends(get_pagination_params),
    status_filter: Annotated[str, Query(alias="status")] = "pending_review",
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: CommerceService = Depends(get_commerce_service),
) -> PaginatedResponse[DraftOrderDetailResponse]:
    return await service.list_draft_orders(
        principal,
        business_id,
        pagination=pagination,
        status_filter=status_filter,
    )


@router.get(
    "/{business_id}/orders/drafts/{draft_order_id}",
    response_model=DraftOrderDetailResponse,
)
async def get_draft_order(
    business_id: str,
    draft_order_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: CommerceService = Depends(get_commerce_service),
) -> DraftOrderDetailResponse:
    return await service.get_draft_order(principal, business_id, draft_order_id)


@router.post(
    "/{business_id}/orders/drafts/{draft_order_id}/confirm",
    response_model=OrderResponse,
)
async def confirm_draft_order(
    business_id: str,
    draft_order_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: CommerceService = Depends(get_commerce_service),
) -> OrderResponse:
    return await service.confirm_draft_order(principal, business_id, draft_order_id)


@router.post(
    "/{business_id}/orders/drafts/{draft_order_id}/reject",
    response_model=DraftOrderDetailResponse,
)
async def reject_draft_order(
    business_id: str,
    draft_order_id: str,
    payload: DraftOrderRejectRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: CommerceService = Depends(get_commerce_service),
) -> DraftOrderDetailResponse:
    return await service.reject_draft_order(principal, business_id, draft_order_id, payload)

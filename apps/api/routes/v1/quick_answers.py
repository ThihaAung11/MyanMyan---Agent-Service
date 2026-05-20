from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from apps.api.dependencies import get_current_principal
from apps.api.pagination import get_pagination_params
from apps.api.routes.v1.businesses import get_business_service
from src.domains.business.schemas import (
    QuickAnswerCreateRequest,
    QuickAnswerResponse,
    QuickAnswerTemplateResponse,
    QuickAnswerUpdateRequest,
)
from src.domains.business.service import BusinessService
from src.domains.identity.entities import AuthenticatedPrincipal
from src.shared.pagination import PaginatedResponse, PaginationParams


router = APIRouter()


@router.post(
    "/{business_id}/quick-answers",
    response_model=QuickAnswerResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_quick_answer(
    business_id: str,
    payload: QuickAnswerCreateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> QuickAnswerResponse:
    return await service.create_quick_answer(principal, business_id, payload)


@router.get(
    "/{business_id}/quick-answers",
    response_model=PaginatedResponse[QuickAnswerResponse],
)
async def list_quick_answers(
    business_id: str,
    pagination: PaginationParams = Depends(get_pagination_params),
    status_filter: Annotated[str, Query(alias="status")] = "active",
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> PaginatedResponse[QuickAnswerResponse]:
    return await service.list_quick_answers(
        principal,
        business_id,
        pagination,
        status_filter,
    )


@router.patch(
    "/{business_id}/quick-answers/{quick_answer_id}",
    response_model=QuickAnswerResponse,
)
async def update_quick_answer(
    business_id: str,
    quick_answer_id: str,
    payload: QuickAnswerUpdateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> QuickAnswerResponse:
    return await service.update_quick_answer(
        principal,
        business_id,
        quick_answer_id,
        payload,
    )


@router.delete(
    "/{business_id}/quick-answers/{quick_answer_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def deactivate_quick_answer(
    business_id: str,
    quick_answer_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> Response:
    await service.deactivate_quick_answer(principal, business_id, quick_answer_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{business_id}/quick-answer-templates",
    response_model=list[QuickAnswerTemplateResponse],
)
async def list_quick_answer_templates(
    business_id: str,
    item_type: str | None = None,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> list[QuickAnswerTemplateResponse]:
    return await service.list_quick_answer_templates(principal, business_id, item_type)

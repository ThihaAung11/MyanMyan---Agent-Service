from fastapi import APIRouter, Depends, status

from apps.api.dependencies import get_current_principal
from apps.api.routes.v1.businesses import get_business_service
from src.domains.business.schemas import (
    AgentPreviewRequest,
    AgentPreviewResponse,
    AgentSettingsCreateRequest,
    AgentSettingsResponse,
    AgentSettingsUpdateRequest,
)
from src.domains.business.service import BusinessService
from src.domains.identity.entities import AuthenticatedPrincipal


router = APIRouter()


@router.post(
    "/{business_id}/agent-settings",
    response_model=AgentSettingsResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_agent_settings(
    business_id: str,
    payload: AgentSettingsCreateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> AgentSettingsResponse:
    return await service.create_agent_settings(principal, business_id, payload)


@router.get("/{business_id}/agent-settings", response_model=AgentSettingsResponse)
async def get_agent_settings(
    business_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> AgentSettingsResponse:
    return await service.get_agent_settings(principal, business_id)


@router.patch("/{business_id}/agent-settings", response_model=AgentSettingsResponse)
async def update_agent_settings(
    business_id: str,
    payload: AgentSettingsUpdateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> AgentSettingsResponse:
    return await service.update_agent_settings(principal, business_id, payload)


@router.post("/{business_id}/agent-settings/activate", response_model=AgentSettingsResponse)
async def activate_agent_settings(
    business_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> AgentSettingsResponse:
    return await service.activate_agent_settings(principal, business_id)


@router.post("/{business_id}/agent-settings/pause", response_model=AgentSettingsResponse)
async def pause_agent_settings(
    business_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> AgentSettingsResponse:
    return await service.pause_agent_settings(principal, business_id)


@router.post("/{business_id}/agent-settings/preview", response_model=AgentPreviewResponse)
async def preview_agent_settings(
    business_id: str,
    payload: AgentPreviewRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> AgentPreviewResponse:
    return await service.preview_agent_settings(principal, business_id, payload)

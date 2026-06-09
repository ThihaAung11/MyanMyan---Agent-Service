from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.domains.customer.schemas import (
    PublicAgentResponse,
    PublicCustomerResponse,
    PublicCustomerUpdateRequest,
    PublicMessageExchangeResponse,
    PublicMessageRequest,
    PublicSessionResponse,
    PublicThreadResponse,
)
from src.domains.customer.service import PublicAgentRuntimeService
from src.infrastructure.ai.embeddings import create_embedding_provider
from src.infrastructure.ai.chat import create_structured_decision_provider
from src.infrastructure.database.agent.repository import AgentTraceRepository
from src.infrastructure.database.business.repository import BusinessRepository
from src.infrastructure.database.commerce.repository import CommerceRepository
from src.infrastructure.database.core.repository import CoreRepository
from src.infrastructure.database.files.repository import FilesRepository
from src.infrastructure.database.session import get_db_session
from src.infrastructure.observability.context import get_request_id
from src.shared.config import get_settings


router = APIRouter()
COOKIE_NAME = "myanmyan_customer_session"


def get_public_agent_runtime_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> PublicAgentRuntimeService:
    settings = get_settings()
    return PublicAgentRuntimeService(
        core_repository=CoreRepository(session),
        business_repository=BusinessRepository(session),
        commerce_repository=CommerceRepository(session),
        files_repository=FilesRepository(session),
        embedding_provider=create_embedding_provider(settings),
        decision_provider=create_structured_decision_provider(settings),
        trace_repository=AgentTraceRepository(session),
        rag_top_k=settings.rag_top_k,
        rag_min_similarity=settings.rag_min_similarity,
    )


@router.get("/{public_slug}", response_model=PublicAgentResponse)
async def get_public_agent(
    public_slug: str,
    service: PublicAgentRuntimeService = Depends(get_public_agent_runtime_service),
) -> PublicAgentResponse:
    return await service.get_public_agent(public_slug)


@router.post(
    "/{public_slug}/session",
    response_model=PublicSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_or_restore_session(
    public_slug: str,
    response: Response,
    myanmyan_customer_session: Annotated[str | None, Cookie()] = None,
    service: PublicAgentRuntimeService = Depends(get_public_agent_runtime_service),
) -> PublicSessionResponse:
    payload, anonymous_id, is_new = await service.create_or_restore_session(
        public_slug,
        myanmyan_customer_session,
    )
    response.set_cookie(
        key=COOKIE_NAME,
        value=anonymous_id,
        httponly=True,
        samesite="lax",
        secure=False,
        path="/api/v1/public/agents",
    )
    if not is_new:
        response.status_code = status.HTTP_200_OK
    return payload


@router.get("/{public_slug}/thread", response_model=PublicThreadResponse)
async def get_thread(
    public_slug: str,
    myanmyan_customer_session: Annotated[str | None, Cookie()] = None,
    service: PublicAgentRuntimeService = Depends(get_public_agent_runtime_service),
) -> PublicThreadResponse:
    return await service.get_thread(public_slug, myanmyan_customer_session)


@router.post(
    "/{public_slug}/thread/messages",
    response_model=PublicMessageExchangeResponse,
    status_code=status.HTTP_201_CREATED,
)
async def post_message(
    public_slug: str,
    payload: PublicMessageRequest,
    myanmyan_customer_session: Annotated[str | None, Cookie()] = None,
    service: PublicAgentRuntimeService = Depends(get_public_agent_runtime_service),
) -> PublicMessageExchangeResponse:
    return await service.post_message(
        public_slug,
        myanmyan_customer_session,
        payload,
        request_id=get_request_id(),
    )


@router.patch("/{public_slug}/customer", response_model=PublicCustomerResponse)
async def update_customer(
    public_slug: str,
    payload: PublicCustomerUpdateRequest,
    myanmyan_customer_session: Annotated[str | None, Cookie()] = None,
    service: PublicAgentRuntimeService = Depends(get_public_agent_runtime_service),
) -> PublicCustomerResponse:
    return await service.update_customer(public_slug, myanmyan_customer_session, payload)

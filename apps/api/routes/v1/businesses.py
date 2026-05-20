from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.dependencies import get_current_principal
from src.domains.business.schemas import (
    BusinessCreateRequest,
    BusinessResponse,
    BusinessUpdateRequest,
)
from src.domains.business.service import BusinessService
from src.domains.files.schemas import UploadedFileLinkResponse
from src.domains.identity.entities import AuthenticatedPrincipal
from src.infrastructure.database.business.repository import BusinessRepository
from src.infrastructure.database.core.repository import CoreRepository
from src.infrastructure.database.files.repository import FilesRepository
from src.infrastructure.database.session import get_db_session
from src.infrastructure.storage.local import LocalFileStorage
from src.shared.config import get_settings


router = APIRouter()


def get_business_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> BusinessService:
    settings = get_settings()
    return BusinessService(
        core_repository=CoreRepository(session),
        business_repository=BusinessRepository(session),
        files_repository=FilesRepository(session),
        file_storage=LocalFileStorage(settings.local_storage_root),
        max_document_size_bytes=settings.max_document_size_bytes,
    )


async def _upload_metadata(file: UploadFile) -> tuple[str, str, bytes]:
    content = await file.read()
    return file.filename or "image", file.content_type or "", content


@router.post("", response_model=BusinessResponse, status_code=status.HTTP_201_CREATED)
async def create_business(
    payload: BusinessCreateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> BusinessResponse:
    return await service.create_business(principal, payload)


@router.get("/current", response_model=BusinessResponse)
async def get_current_business(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> BusinessResponse:
    return await service.get_current_business(principal)


@router.patch("/{business_id}", response_model=BusinessResponse)
async def update_business(
    business_id: str,
    payload: BusinessUpdateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> BusinessResponse:
    return await service.update_business(principal, business_id, payload)


@router.post(
    "/{business_id}/profile-image",
    response_model=UploadedFileLinkResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_profile_image(
    business_id: str,
    file: Annotated[UploadFile, File()],
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> UploadedFileLinkResponse:
    filename, mime_type, content = await _upload_metadata(file)
    return await service.attach_image(
        principal,
        business_id=business_id,
        entity_type="user",
        entity_id=principal.user_id,
        purpose="profile_image",
        filename=filename,
        mime_type=mime_type,
        content=content,
    )


@router.post(
    "/{business_id}/logo",
    response_model=UploadedFileLinkResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_business_logo(
    business_id: str,
    file: Annotated[UploadFile, File()],
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> UploadedFileLinkResponse:
    filename, mime_type, content = await _upload_metadata(file)
    return await service.attach_image(
        principal,
        business_id=business_id,
        entity_type="business",
        entity_id=business_id,
        purpose="logo",
        filename=filename,
        mime_type=mime_type,
        content=content,
    )

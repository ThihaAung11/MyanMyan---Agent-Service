from typing import Annotated

from fastapi import APIRouter, Depends, File, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.dependencies import get_current_principal
from apps.api.pagination import get_pagination_params
from src.domains.business.schemas import (
    BusinessCreateRequest,
    BusinessItemCreateRequest,
    BusinessItemResponse,
    BusinessItemUpdateRequest,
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
from src.shared.pagination import PaginatedResponse, PaginationParams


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
        purpose="avatar",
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


@router.post(
    "/{business_id}/items",
    response_model=BusinessItemResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_item(
    business_id: str,
    payload: BusinessItemCreateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> BusinessItemResponse:
    return await service.create_item(principal, business_id, payload)


@router.get(
    "/{business_id}/items",
    response_model=PaginatedResponse[BusinessItemResponse],
)
async def list_items(
    business_id: str,
    pagination: PaginationParams = Depends(get_pagination_params),
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> PaginatedResponse[BusinessItemResponse]:
    return await service.list_items(principal, business_id, pagination)


@router.patch("/{business_id}/items/{item_id}", response_model=BusinessItemResponse)
async def update_item(
    business_id: str,
    item_id: str,
    payload: BusinessItemUpdateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> BusinessItemResponse:
    return await service.update_item(principal, business_id, item_id, payload)


@router.delete("/{business_id}/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_item(
    business_id: str,
    item_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> Response:
    await service.delete_item(principal, business_id, item_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{business_id}/items/{item_id}/image",
    response_model=UploadedFileLinkResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_item_image(
    business_id: str,
    item_id: str,
    file: Annotated[UploadFile, File()],
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: BusinessService = Depends(get_business_service),
) -> UploadedFileLinkResponse:
    filename, mime_type, content = await _upload_metadata(file)
    return await service.attach_image(
        principal,
        business_id=business_id,
        entity_type="business_item",
        entity_id=item_id,
        purpose="image",
        filename=filename,
        mime_type=mime_type,
        content=content,
    )

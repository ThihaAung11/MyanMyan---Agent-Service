from typing import Generic, TypeVar

from pydantic import BaseModel, Field


T = TypeVar("T")


class PaginationParams(BaseModel):
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    limit: int
    offset: int
    total: int
    total_pages: int
    has_more: bool


def paginated_response(
    *,
    items: list[T],
    total: int,
    params: PaginationParams,
) -> PaginatedResponse[T]:
    total_pages = (total + params.limit - 1) // params.limit if total > 0 else 0
    return PaginatedResponse(
        items=items,
        limit=params.limit,
        offset=params.offset,
        total=total,
        total_pages=total_pages,
        has_more=params.offset + len(items) < total,
    )

from pydantic import BaseModel, field_validator


class BusinessCreateRequest(BaseModel):
    name: str
    timezone: str = "UTC"
    default_language: str = "en"

    @field_validator("default_language")
    @classmethod
    def validate_default_language(cls, value: str) -> str:
        if value not in {"en", "my"}:
            raise ValueError("default_language must be en or my")
        return value


class BusinessUpdateRequest(BaseModel):
    name: str | None = None
    timezone: str | None = None
    default_language: str | None = None
    status: str | None = None

    @field_validator("default_language")
    @classmethod
    def validate_default_language(cls, value: str | None) -> str | None:
        if value is not None and value not in {"en", "my"}:
            raise ValueError("default_language must be en or my")
        return value


class BusinessResponse(BaseModel):
    id: str
    name: str
    slug: str
    timezone: str
    default_language: str
    status: str
    role: str | None = None


class BusinessItemCreateRequest(BaseModel):
    name: str
    description: str | None = None
    price: float | None = None
    currency: str | None = None
    status: str = "active"


class BusinessItemUpdateRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    price: float | None = None
    currency: str | None = None
    status: str | None = None


class BusinessItemResponse(BaseModel):
    id: str
    business_id: str
    name: str
    description: str | None = None
    price: float | None = None
    currency: str | None = None
    status: str


class DocumentCreateRequest(BaseModel):
    business_id: str
    title: str
    description: str | None = None
    is_active: bool = True


class DocumentResponse(BaseModel):
    id: str
    business_id: str
    title: str
    description: str | None = None
    is_active: bool

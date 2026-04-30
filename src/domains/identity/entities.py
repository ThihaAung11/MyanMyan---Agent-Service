from dataclasses import dataclass
from datetime import datetime

from src.domains.identity.value_objects import AuthProvider, UserRole, UserStatus


@dataclass(frozen=True)
class User:
    id: str
    email: str
    full_name: str | None
    avatar_file_id: str | None
    avatar_url: str | None
    role: UserRole
    status: UserStatus
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class ExternalIdentity:
    id: str
    user_id: str
    provider: AuthProvider
    provider_subject: str
    email: str


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    user_id: str
    email: str
    role: UserRole
    business_id: str | None = None

from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.domains.identity.entities import User
from src.domains.identity.ports import UserRepository
from src.domains.identity.schemas import GoogleOAuthProfile
from src.domains.identity.value_objects import UserRole, UserStatus
from src.infrastructure.database.core.orm import PasswordCredentialORM, UserORM
from src.shared.time import utc_now


class SqlAlchemyUserRepository(UserRepository):
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_email(self, email: str) -> User | None:
        result = await self.session.execute(
            select(UserORM).where(UserORM.email == email.lower()).limit(1)
        )
        row = result.scalar_one_or_none()
        if row is None:
            return None
        return _to_user(row)

    async def get_password_hash(self, *, user_id: str) -> str | None:
        result = await self.session.execute(
            select(PasswordCredentialORM.password_hash)
            .where(PasswordCredentialORM.user_id == user_id)
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def create_email_user(
        self,
        *,
        email: str,
        full_name: str | None,
        password_hash: str,
    ) -> User:
        normalized_email = email.lower()
        existing = await self.get_by_email(normalized_email)
        if existing is not None:
            await self._ensure_password_credential(
                user_id=existing.id,
                password_hash=password_hash,
            )
            return existing

        user_row = UserORM(
            id=str(uuid4()),
            email=normalized_email,
            full_name=full_name,
            role=UserRole.BUSINESS_OWNER.value,
            status=UserStatus.ACTIVE.value,
        )
        self.session.add(user_row)
        await self.session.flush()

        await self._ensure_password_credential(
            user_id=user_row.id,
            password_hash=password_hash,
        )
        return _to_user(user_row)

    async def upsert_google_user(self, profile: GoogleOAuthProfile) -> User:
        raise NotImplementedError("Wire SQLAlchemy session before using this repository")

    async def _ensure_password_credential(
        self,
        *,
        user_id: str,
        password_hash: str,
    ) -> None:
        existing_hash = await self.get_password_hash(user_id=user_id)
        if existing_hash is not None:
            return

        self.session.add(
            PasswordCredentialORM(
                id=str(uuid4()),
                user_id=user_id,
                password_hash=password_hash,
            )
        )
        await self.session.flush()


def _to_user(row: UserORM) -> User:
    return User(
        id=row.id,
        email=row.email,
        full_name=row.full_name,
        avatar_file_id=None,
        avatar_url=None,
        role=UserRole(row.role),
        status=UserStatus(row.status),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def build_temporary_user_from_profile(profile: GoogleOAuthProfile) -> User:
    now = utc_now()
    return User(
        id=f"google:{profile.provider_subject}",
        email=str(profile.email),
        full_name=profile.full_name,
        avatar_file_id=None,
        avatar_url=str(profile.avatar_url) if profile.avatar_url else None,
        role=UserRole.BUSINESS_OWNER,
        status=UserStatus.ACTIVE,
        created_at=now,
        updated_at=now,
    )

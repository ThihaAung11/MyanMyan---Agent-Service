from src.domains.identity.entities import User
from src.domains.identity.ports import UserRepository
from src.domains.identity.schemas import GoogleOAuthProfile
from src.domains.identity.value_objects import UserRole, UserStatus
from src.shared.time import utc_now


class SqlAlchemyUserRepository(UserRepository):
    async def get_by_email(self, email: str) -> User | None:
        raise NotImplementedError("Wire SQLAlchemy session before using this repository")

    async def upsert_google_user(self, profile: GoogleOAuthProfile) -> User:
        raise NotImplementedError("Wire SQLAlchemy session before using this repository")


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

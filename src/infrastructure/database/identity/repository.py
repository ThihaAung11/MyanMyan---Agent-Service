from src.domains.identity.entities import User
from src.domains.identity.ports import UserRepository
from src.domains.identity.schemas import GoogleOAuthProfile


class SqlAlchemyUserRepository(UserRepository):
    async def get_by_email(self, email: str) -> User | None:
        raise NotImplementedError("Wire SQLAlchemy session before using this repository")

    async def upsert_google_user(self, profile: GoogleOAuthProfile) -> User:
        raise NotImplementedError("Wire SQLAlchemy session before using this repository")

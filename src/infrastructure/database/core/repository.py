from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.core.orm import UserORM


class CoreRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_user_profile(self, user_id: str) -> UserORM | None:
        result = await self.session.execute(select(UserORM).where(UserORM.id == user_id))
        return result.scalar_one_or_none()

    async def update_user_full_name(self, user_id: str, full_name: str | None) -> UserORM | None:
        user = await self.get_user_profile(user_id)
        if user is None:
            return None
        user.full_name = full_name
        await self.session.flush()
        return user

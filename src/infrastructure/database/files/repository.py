from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.files.orm import FileLinkORM, FileORM


class FilesRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_file(self, file_row: FileORM) -> FileORM:
        self.session.add(file_row)
        await self.session.flush()
        return file_row

    async def attach_file(self, link_row: FileLinkORM) -> FileLinkORM:
        self.session.add(link_row)
        await self.session.flush()
        return link_row

    async def list_entity_files(
        self,
        business_id: str,
        entity_type: str,
        entity_id: str,
    ) -> list[FileLinkORM]:
        result = await self.session.execute(
            select(FileLinkORM).where(
                FileLinkORM.business_id == business_id,
                FileLinkORM.entity_type == entity_type,
                FileLinkORM.entity_id == entity_id,
            )
        )
        return list(result.scalars().all())

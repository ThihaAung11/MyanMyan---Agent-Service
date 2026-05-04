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

    async def create_linked_file(
        self,
        *,
        file_id: str,
        link_id: str,
        business_id: str,
        bucket: str,
        path: str,
        mime_type: str,
        size_bytes: int,
        uploaded_by_user_id: str,
        entity_type: str,
        entity_id: str,
        purpose: str,
        sort_order: int = 0,
    ) -> tuple[FileORM, FileLinkORM]:
        file_row = await self.create_file(
            FileORM(
                id=file_id,
                business_id=business_id,
                bucket=bucket,
                path=path,
                mime_type=mime_type,
                size_bytes=size_bytes,
                uploaded_by_user_id=uploaded_by_user_id,
            )
        )
        link_row = await self.attach_file(
            FileLinkORM(
                id=link_id,
                business_id=business_id,
                file_id=file_id,
                entity_type=entity_type,
                entity_id=entity_id,
                purpose=purpose,
                sort_order=sort_order,
            )
        )
        return file_row, link_row

    async def get_file(self, file_id: str) -> FileORM | None:
        result = await self.session.execute(
            select(FileORM).where(FileORM.id == file_id).limit(1)
        )
        return result.scalar_one_or_none()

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

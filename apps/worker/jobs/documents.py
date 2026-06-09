import asyncio

from sqlalchemy.ext.asyncio import AsyncSession

from src.domains.files.ports import FileStorage
from src.domains.knowledge.service import EmbeddingProvider, chunk_text, extract_text
from src.infrastructure.ai.embeddings import create_embedding_provider
from src.infrastructure.database.business.orm import DocumentORM
from src.infrastructure.database.business.repository import BusinessRepository
from src.infrastructure.database.files.repository import FilesRepository
from src.infrastructure.database.session import create_session_factory
from src.infrastructure.storage.local import LocalFileStorage
from src.shared.config import get_settings


async def process_document_indexing_jobs(
    *,
    session: AsyncSession,
    file_storage: FileStorage,
    embedding_provider: EmbeddingProvider | None = None,
    limit: int = 10,
) -> int:
    settings = get_settings()
    embedding_provider = embedding_provider or create_embedding_provider(settings)
    business_repository = BusinessRepository(session)
    files_repository = FilesRepository(session)
    jobs = await business_repository.list_pending_document_indexing_jobs(limit=limit)
    processed = 0
    for job in jobs:
        document = await session.get(DocumentORM, job.document_id)
        await business_repository.mark_document_indexing_started(job, document)
        try:
            if document is None:
                raise ValueError("Document not found")
            if document.current_file_id != job.file_id:
                raise ValueError("Document source file is no longer current")
            file_row = await files_repository.get_file(job.file_id)
            if file_row is None:
                raise ValueError("Document source file metadata not found")
            content = await file_storage.read(bucket=file_row.bucket, path=file_row.path)
            if not content:
                raise ValueError("Document source file is empty")
            text = extract_text(content, file_row.mime_type)
            chunks = chunk_text(text)
            if not chunks:
                raise ValueError("Document source file has no extractable text")
            embeddings = await embedding_provider.embed_texts(chunks)
            await business_repository.replace_knowledge_chunks(
                business_id=document.business_id,
                source_type="business_document",
                source_id=document.id,
                source_version=document.current_file_version,
                chunks=[
                    {
                        "title": document.title,
                        "content": chunk,
                        "embedding": embeddings[index],
                        "metadata": {
                            "document_id": document.id,
                            "file_id": file_row.id,
                            "file_version": document.current_file_version,
                            "chunk_index": index,
                        },
                    }
                    for index, chunk in enumerate(chunks)
                ],
            )
        except Exception as error:
            await business_repository.mark_document_indexing_failed(
                job,
                document,
                error=str(error),
            )
        else:
            await business_repository.mark_document_indexed(job, document)
        processed += 1
    return processed


async def run_once(limit: int = 10) -> int:
    settings = get_settings()
    session_factory = create_session_factory()
    async with session_factory() as session:
        processed = await process_document_indexing_jobs(
            session=session,
            file_storage=LocalFileStorage(settings.local_storage_root),
            embedding_provider=create_embedding_provider(settings),
            limit=limit,
        )
        await session.commit()
        return processed


def main() -> None:
    processed = asyncio.run(run_once())
    print(f"processed_document_indexing_jobs={processed}")


if __name__ == "__main__":
    main()

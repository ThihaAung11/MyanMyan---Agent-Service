import asyncio

from sqlalchemy.ext.asyncio import AsyncSession

from src.infrastructure.database.commerce.repository import CommerceRepository
from src.infrastructure.database.session import create_session_factory


async def process_message_jobs(
    *,
    session: AsyncSession,
    limit: int = 10,
) -> int:
    repository = CommerceRepository(session)
    jobs = await repository.list_pending_message_processing_jobs(limit=limit)
    processed = 0
    for job in jobs:
        await repository.mark_message_processing_job_started(job)
        try:
            messages = await repository.list_thread_messages(job.thread_id)
            if not messages:
                raise ValueError("Thread has no messages")
            await repository.mark_message_processing_job_completed(job)
        except Exception as error:
            await repository.mark_message_processing_job_failed(job, error=str(error))
        processed += 1
    return processed


async def run_once(limit: int = 10) -> int:
    session_factory = create_session_factory()
    async with session_factory() as session:
        processed = await process_message_jobs(session=session, limit=limit)
        await session.commit()
        return processed


def main() -> None:
    processed = asyncio.run(run_once())
    print(f"processed_message_jobs={processed}")


if __name__ == "__main__":
    main()

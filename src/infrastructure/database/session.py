from collections.abc import AsyncIterator
from functools import lru_cache
from typing import Any
from uuid import uuid4

from sqlalchemy.engine import URL, make_url
from sqlalchemy.pool import NullPool
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.shared.config import get_settings


def make_async_database_url(database_url: str) -> URL:
    url = make_url(database_url)
    if url.drivername in {"postgresql", "postgresql+psycopg2"}:
        url = url.set(drivername="postgresql+asyncpg")
    if url.drivername == "sqlite":
        return url.set(drivername="sqlite+aiosqlite")
    if url.drivername == "postgresql+asyncpg":
        return url.difference_update_query(["pgbouncer"])
    return url


def make_async_engine_config(database_url: str) -> tuple[URL, dict[str, Any]]:
    raw_url = make_url(database_url)
    url = make_async_database_url(database_url)
    kwargs: dict[str, Any] = {"pool_pre_ping": True}

    if raw_url.query.get("pgbouncer") == "true":
        url = url.update_query_dict({"prepared_statement_cache_size": "0"})
        kwargs["poolclass"] = NullPool
        kwargs["connect_args"] = {
            "statement_cache_size": 0,
            "prepared_statement_name_func": lambda: f"__asyncpg_{uuid4()}__",
        }

    return url, kwargs


@lru_cache
def create_session_factory() -> async_sessionmaker[AsyncSession]:
    settings = get_settings()
    url, engine_kwargs = make_async_engine_config(settings.database_url)
    engine = create_async_engine(url, **engine_kwargs)
    return async_sessionmaker(engine, expire_on_commit=False)


async def get_db_session() -> AsyncIterator[AsyncSession]:
    session_factory = create_session_factory()
    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise

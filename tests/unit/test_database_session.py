import pytest
from sqlalchemy.pool import NullPool

import src.infrastructure.database.session as session_module
from src.infrastructure.database.session import (
    get_db_session,
    make_async_database_url,
    make_async_engine_config,
)


class FakeSession:
    def __init__(self) -> None:
        self.committed = False
        self.rolled_back = False

    async def __aenter__(self) -> "FakeSession":
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def commit(self) -> None:
        self.committed = True

    async def rollback(self) -> None:
        self.rolled_back = True


def test_make_async_database_url_uses_async_postgres_driver() -> None:
    url = make_async_database_url("postgresql://user:pass@localhost:5432/app")

    assert url.drivername == "postgresql+asyncpg"
    assert url.password == "pass"


def test_make_async_database_url_replaces_psycopg2_driver() -> None:
    url = make_async_database_url("postgresql+psycopg2://user:pass@localhost:5432/app")

    assert url.drivername == "postgresql+asyncpg"
    assert url.password == "pass"


def test_make_async_database_url_keeps_existing_async_driver() -> None:
    url = make_async_database_url("postgresql+asyncpg://user:pass@localhost:5432/app")

    assert url.drivername == "postgresql+asyncpg"
    assert url.password == "pass"


def test_make_async_database_url_removes_pgbouncer_query_for_asyncpg() -> None:
    url = make_async_database_url(
        "postgresql://user:pass@localhost:5432/app?pgbouncer=true&ssl=require"
    )

    assert url.drivername == "postgresql+asyncpg"
    assert "pgbouncer" not in url.query
    assert url.query["ssl"] == "require"


def test_make_async_engine_config_disables_prepared_statement_conflicts_for_pgbouncer() -> None:
    url, kwargs = make_async_engine_config(
        "postgresql://user:pass@localhost:6543/app?pgbouncer=true"
    )

    assert url.drivername == "postgresql+asyncpg"
    assert "pgbouncer" not in url.query
    assert url.query["prepared_statement_cache_size"] == "0"
    assert kwargs["pool_pre_ping"] is True
    assert kwargs["poolclass"] is NullPool
    assert kwargs["connect_args"]["statement_cache_size"] == 0
    assert kwargs["connect_args"]["prepared_statement_name_func"]().startswith(
        "__asyncpg_"
    )


async def test_get_db_session_commits_successful_request(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_session = FakeSession()

    monkeypatch.setattr(session_module, "create_session_factory", lambda: lambda: fake_session)

    session_generator = get_db_session()
    yielded_session = await anext(session_generator)
    assert yielded_session is fake_session

    try:
        await anext(session_generator)
    except StopAsyncIteration:
        pass

    assert fake_session.committed is True
    assert fake_session.rolled_back is False


async def test_get_db_session_rolls_back_failed_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_session = FakeSession()

    monkeypatch.setattr(session_module, "create_session_factory", lambda: lambda: fake_session)

    session_generator = get_db_session()
    yielded_session = await anext(session_generator)
    assert yielded_session is fake_session

    with pytest.raises(RuntimeError):
        await session_generator.athrow(RuntimeError("request failed"))

    assert fake_session.committed is False
    assert fake_session.rolled_back is True

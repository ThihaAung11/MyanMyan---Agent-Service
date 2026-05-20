# Myan Myan Agent Instructions

This file is the short rulebook loaded every session. Keep product requirements, decisions, progress, and task planning in `PROJECT_SPEC.md`, `PROJECT_STATE.md`, and `PROJECT_TASKS.md`.

## Commands

- Run all tests: `uv run pytest`
- Run one test file: `uv run pytest tests/path/to_test.py`
- Run migrations: `uv run alembic upgrade head`
- Check current migration: `uv run alembic current`

## Architecture Rules

- Use a modular monolith backend with one API process and one worker process.
- Keep business logic in `src/domains/`.
- Keep HTTP routes in `apps/api/routes/`.
- Keep background jobs in `apps/worker/jobs/`.
- Keep technical integrations in `src/infrastructure/`.
- Keep shared utilities in `src/shared/`.
- Domain code must not import FastAPI, SQLAlchemy sessions, Redis clients, OpenAI SDKs, or infrastructure modules.
- Routes may wire dependencies, but must not contain business logic or database queries.

## Naming Rules

- `entities.py`: pure domain objects.
- `value_objects.py`: small immutable domain values.
- `schemas.py`: Pydantic request/response schemas.
- `service.py`: business logic.
- `ports.py`: interfaces for external dependencies.
- `events.py`: domain/application events.
- `orm.py`: SQLAlchemy models.
- `repository.py`: data access implementation.

SQLAlchemy models belong in `src/infrastructure/database/<domain>/`.

## Testing Rules

- Use TDD by default.
- Before production changes, write or update the smallest failing test that describes expected behavior.
- Run the focused test and confirm it fails for the right reason.
- Implement the simplest code that makes it pass.
- Add integration tests when behavior crosses routes, repositories, workers, database, queue, LLM adapters, or external clients.
- Do not skip tests for auth, permissions, tenant isolation, OTP, human handoff, message processing, draft orders, or document ingestion.

## Database Rules

- Use SQLAlchemy ORM and Alembic migrations.
- Keep migrations in `migrations/`.
- Do not generate Alembic revision files unless explicitly requested.
- Every new ORM module must be imported in `migrations/env.py`.
- Store timestamps in UTC and convert timezone only at API/UI boundaries.
- Current supported business languages are only `en` and `my`.
- Keep Alembic limited to app-owned schemas: `core`, `files`, `business`, `commerce`.

## API Rules

- Use versioned routes under `/api/v1`.
- Use `/internal/v1` only for internal workflows.
- Keep request/response contracts in domain `schemas.py`.
- Return consistent JSON errors.
- Include request IDs in logs and error responses.

## Security Rules

- Enforce authorization and tenant isolation in services/use cases, not only route handlers.
- Never log secrets, tokens, OTP values, passwords, customer private data, or full LLM prompts unless explicitly safe.
- Store OTP and reset tokens as hashes only.
- OTP and reset tokens must be short-lived and single-use.
- Apply strict file upload allow-lists and size limits before processing.

## Documentation Rules

- Update `CHANGELOG.md` for user-visible or API-visible changes.
- Update `PROJECT_SPEC.md` when product decisions or rejected approaches change.
- Update `PROJECT_STATE.md` when completing a meaningful vertical slice.
- Update `PROJECT_TASKS.md` when dependencies or next task order changes.

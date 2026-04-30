# Myan Myan Agent Instructions

## Product

Myan Myan is a platform for business owners to set up a customer support agent that can answer customer questions, use business items and documents as knowledge, create draft orders, summarize conversations, and hand off to a human when needed.

## User Stories

- A business owner can add and manage business items.
- A business owner can upload extra documents for the agent to use as knowledge.
- A business owner can set up a customer support agent with one click.
- The agent can use business items and uploaded documents when answering customers.
- A business owner can see and manage orders.
- The agent can create a draft order, but the business owner must confirm it.
- A business owner can see customer message threads.
- A business owner can reply to customers inside a thread.
- A business owner can request a summary of a message thread.
- The agent can suggest replies when needed.
- The agent can trigger human handoff when confidence is low, the customer asks for a human, or the action is risky.
- Later, business items may be imported from Facebook.

## Architecture Choice

Use a modular monolith backend with one API process and one worker process.

Preferred structure:

```text
backend/
  apps/
    api/
    worker/
  src/
    domains/
      business/
      agent/
      order/
      customer/
    infrastructure/
      database/
      queue/
      llm/
      vector_store/
      storage/
      observability/
    shared/
  migrations/
    env.py
    script.py.mako
    versions/
  tests/
  deploy/
```

## Domain Rules

- Keep code clean, simple, and understandable.
- Do not add complicated abstractions unless they solve a real current problem.
- Prefer straightforward implementation over clever patterns.
- Keep files and functions small enough to understand quickly.
- If a simple solution works for the current product stage, use it.
- Keep business logic inside `src/domains/`.
- Keep technical integrations inside `src/infrastructure/`.
- Keep shared utilities inside `src/shared/`.
- Keep HTTP routes inside `apps/api/routes/`.
- Keep background jobs inside `apps/worker/jobs/`.
- Do not put business logic in routes.
- Do not put database queries in routes.
- Do not put LLM provider-specific code in domain services.

## Naming Rules

Use these names consistently:

```text
entities.py = pure domain/business objects
value_objects.py = small immutable domain values
schemas.py = Pydantic request/response schemas
service.py = business logic
ports.py = interfaces for external dependencies
events.py = domain/application events
orm.py = SQLAlchemy database models
repository.py = data access implementation
```

SQLAlchemy models belong in infrastructure:

```text
src/infrastructure/database/<domain>/orm.py
src/infrastructure/database/<domain>/repository.py
```

Domain entities belong in domains:

```text
src/domains/<domain>/entities.py
```

## Dependency Rules

Allowed:

```text
routes -> domain service/use case
worker jobs -> domain service/use case
domain -> ports/interfaces
infrastructure -> domain ports/entities
```

Not allowed:

```text
domain -> infrastructure
domain -> FastAPI
domain -> SQLAlchemy session
domain -> Redis client
domain -> OpenAI SDK directly
```

## AI Agent Rules

- Agent logic belongs in the `agent` domain.
- LLM provider adapters belong in `src/infrastructure/llm/`.
- Vector search adapters belong in `src/infrastructure/vector_store/`.
- Queue code belongs in `src/infrastructure/queue/`.
- Prompt templates may live in `src/domains/agent/prompts.py` if they are product behavior, or `src/infrastructure/llm/` if provider-specific.
- The agent may create draft orders only.
- Final order confirmation must be done by the business owner or an approved backend workflow.
- Human handoff must stop auto-replies until the conversation is returned to agent mode.

## Worker Rules

- Slow work must run in the worker, not inside HTTP request handlers.
- Use worker jobs for message processing, document indexing, thread summarization, and notifications.
- Jobs must be idempotent when possible.
- Store enough state to safely retry failed jobs.

## Database And Migration Rules

- Use SQLAlchemy for ORM.
- Use Pydantic for API schemas.
- Keep Alembic migrations in `migrations/`.
- One backend repo should own all migrations.
- Every time a new ORM/SQLAlchemy model is created, ensure its module is imported in `migrations/env.py` so Alembic autogenerate can detect it.
- Do not generate Alembic migration revision files unless the user explicitly requests migration file generation.
- Store timestamps in UTC.
- Convert timezone only at API/UI boundaries.
- Business timezone and language should be configurable per business.
- Language support must be scalable, but current supported languages are only English (`en`) and Burmese (`my`).
- All language validation and defaults must enforce `en` and `my` for now.
- New features that touch user-facing text or knowledge content must preserve this language constraint and fallback behavior.

## TDD Rules

- Use TDD by default.
- Before writing production code, write or update the smallest failing test that describes the expected behavior.
- Run the focused test and confirm it fails for the right reason.
- Write the simplest production code that makes the test pass.
- Refactor only after the test is passing.
- Add or update integration tests when behavior crosses routes, repositories, workers, database, queue, LLM adapters, or external clients.
- Do not skip tests for auth, permissions, draft order creation, human handoff, message processing, or document ingestion.
- Unit test domain services without database/network calls.
- Integration test repositories and API routes.
- E2E test critical flows:
  - customer message -> agent reply
  - customer message -> draft order -> owner confirmation
  - customer asks for human -> handoff -> human reply
  - document upload -> indexing -> agent uses knowledge

## API Rules

- Use versioned API routes.
- Start with `/api/v1`.
- Use `/internal/v1` only for internal workflows.
- Keep request/response contracts in `schemas.py`.
- Return consistent errors.
- Include request IDs in logs.

## Auth OTP Rules

- Account creation and forgot-password flows use email OTP.
- OTP must be short-lived and single-use.
- OTP values must never be stored in plain text; store only hashed OTP values.
- OTP send and verify endpoints must be rate-limited.

## Production Rules

- Use structured logging.
- Add global error handling.
- Add error monitoring.
- Add health check endpoints.
- Add idempotency for message processing and draft order creation.
- Never log secrets, access tokens, customer private data, or full LLM prompts unless explicitly safe.

## Security Rules

- Follow secure-by-default behavior for every new endpoint and workflow.
- Validate and sanitize all external input (body, query, headers, path params, file metadata).
- Enforce authorization checks in service/use-case logic, not only in route handlers.
- Enforce tenant isolation for all business-scoped queries (`business_id` required).
- Use least privilege for database, storage buckets, and third-party service credentials.
- Never log secrets, tokens, OTP values, passwords, or raw sensitive customer data.
- Store OTP and password-reset tokens as hashes only; never store plaintext token values.
- OTP and reset tokens must be short-lived, single-use, and rate-limited.
- Apply strict file upload allow-lists (MIME types and size limits) before processing.
- Add security-focused tests for auth, permissions, tenant boundaries, and OTP flows.

## Current Priority

Build the simplest working version first:

1. Business items and documents.
2. One-click agent setup.
3. Web chat message flow.
4. Agent worker response.
5. Human handoff.
6. Draft order creation.
7. Business owner confirmation.
8. Thread summary and suggested reply.

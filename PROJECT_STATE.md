# Myan Myan Project State

This file tracks the active reality of the project. Update it after meaningful vertical slices are completed.

## Current Date

2026-05-20

## Current Focus

Stabilize the backend foundation for the Myan Myan web platform before expanding to full agent/chat workflows.

## Completed Or Mostly Completed

- FastAPI app scaffold with `/health`.
- Versioned auth routes under `/api/v1/auth`.
- Structured logging and request ID middleware.
- Global JSON error handling.
- Sentry-compatible error monitoring scaffold.
- CORS configuration.
- SQLAlchemy async database session setup.
- Supabase PgBouncer-safe asyncpg settings.
- Alembic configured for app-owned schemas only.
- Auth registration with email OTP.
- Login with persisted UUID-backed users.
- Forgot-password and reset-password flow.
- Password hashing with Argon2.
- JWT access-token service.
- Business setup routes.
- Business item create/list/update/delete routes.
- Business item type, availability mode, owner-confirmation flag, and flexible options in code/model/API.
- Business item pagination response with `items`, `limit`, `offset`, `total`, `total_pages`, `has_more`.
- Business-scoped Quick Answer template endpoint with English and Unicode Myanmar starter content.
- Business-scoped Quick Answer create/list/update/deactivate API.
- Business-scoped document metadata and resource-owned document source file upload API.
- Business-scoped agent settings with public slug, activate/pause controls, and owner preview.
- OpenAPI groups business profile, business items, Quick Answers, business documents, and agent settings under separate tags while keeping business-scoped URLs.
- Profile image, business logo, and business item image upload endpoints.
- Local file storage adapter for MVP uploads.
- Basic repositories for core, business, files, commerce, and identity.
- Changelog guard test.

## Current Database Schemas

- `core`: users, businesses, memberships, identities, password credentials, OTP, pending registration, reset tokens.
- `business`: business items, FAQs, documents, agent settings.
- `files`: files, file links.
- `commerce`: customers, customer channel identities, draft orders, orders, order items.

## Known Gaps

- Alembic migration is still needed for business item extension fields in real databases.
- Documents do not yet have indexing status fields or a worker-backed indexing flow.
- Public customer agent runtime routes do not exist yet.
- Customer web sessions do not exist yet.
- Message threads and messages do not exist yet.
- Human handoff workflow is not implemented yet.
- Suggested replies and thread summaries are not implemented yet.
- Worker process/jobs are not implemented yet.
- Rate limiting for OTP is required but not implemented yet.
- Google OAuth persistence remains temporary/follow-up.

## Important Current Decisions

- Keep `AGENTS.md` short and operational.
- Keep product requirements and decisions in `PROJECT_SPEC.md`.
- Keep execution status here.
- Use one flexible item model for food, bakery, clothing, phone, service, and other.
- Do not build exact inventory tracking for MVP.
- Keep public file upload APIs resource-owned; do not expose a generic `/api/v1/files` upload route for MVP.
- Treat uploaded price lists, menus, and catalogs as document/import sources only until a reviewed item import flow exists.
- Keep owner/admin agent configuration under `/api/v1/businesses/{business_id}/agent-settings`.
- Keep owner preview non-mutating; it must not create public customer sessions, threads, messages, or orders.
- Customer chat starts anonymous; no forced customer login for MVP.
- End customers are not business users.

## Verification Snapshot

Latest known full suite:

```text
uv run pytest
58 passed
```

Re-run tests after any code changes.

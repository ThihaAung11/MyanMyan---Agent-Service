# Changelog

## Unreleased

- Added initial FastAPI auth scaffold.
- Added Google OAuth login start and callback endpoints.
- Added email/password register, login, and forgot-password route scaffolds.
- Added CORS middleware configuration.
- Added Argon2 password hashing adapter.
- Added JWT access-token service and auth context middleware.
- Added identity domain with dashboard user roles: platform admin, business owner, and business staff.
- Added customer session concepts for web, Telegram, and Facebook channel users.
- Added infrastructure separation for SQLAlchemy ORM models and repositories.
- Added shared async database session factory placeholder.
- Added health check endpoint.
- Added Alembic migration folder scaffold.
- Updated agent instructions to require TDD before production code.
- Added initial tests for auth service, JWT, password hashing, and route registration.
- Added JSON logging configuration.
- Added request ID middleware.
- Added global error handlers with consistent error responses.
- Added Sentry-compatible error monitoring scaffold.
- Added agent instruction rules favoring simple, clean, understandable code.
- Added `.env.example` for application configuration.
- Added comma-separated CORS origin parsing for environment config.
- Added migration rule: every new ORM model must be imported in `migrations/env.py`.
- Added 3NF ORM modules for `core`, `files`, `business`, and `commerce` schemas.
- Added minimal app-facing schemas for files, business content, and draft/order payloads.
- Added repository scaffolding for profile, file links, business content, and draft-order confirmation flow.
- Added metadata and repository integration tests for the new schema model.

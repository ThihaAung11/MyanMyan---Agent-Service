# Myan Myan Project State

This file tracks the active reality of the project. Update it after meaningful vertical slices are completed.

## Current Date

2026-05-21

## Current Focus

Stabilize the backend foundation for the Myan Myan web platform before expanding to full agent/chat workflows.

## Completed Or Mostly Completed

- FastAPI app scaffold with `/health`.
- Versioned auth routes under `/api/v1/auth`.
- Structured logging and request ID middleware.
- Global JSON error handling.
- Sentry-compatible error monitoring scaffold.
- Optional LangSmith bootstrap for LangChain/LangGraph tracing.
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
- Public agent runtime with anonymous cookie sessions, one reusable customer thread per agent, message storage, and simple Quick Answer/fallback replies.
- Business inbox APIs for listing threads, viewing messages, staff replies, resolve, and return-to-agent controls.
- Human handoff state transitions: fallback pauses a thread, staff replies remain visible, and resolved threads reopen on new customer messages.
- Document indexing metadata with `not_uploaded`, `pending`, `indexing`, `indexed`, and `failed` states.
- Document source file version tracking using one document row and multiple source file links.
- DB-backed document indexing jobs with a one-shot worker processor and manual retry endpoint.
- Public order/booking intent now creates a draft order inquiry linked to the customer thread.
- Business Orders APIs can list, inspect, confirm, and reject draft order inquiries.
- Agent trace metadata models for runs, graph steps, retrieval hits, and tool calls.
- Pgvector-ready business knowledge chunks with SQLite JSON embedding fallback for tests.
- Document indexing now extracts supported text files, chunks content, embeds chunks, and stores active document knowledge.
- Public agent runtime can answer from active document knowledge chunks after exact Quick Answer matching.
- Public agent message responses include `agent_trace_id`, `confidence`, and `outcome`.
- Public agent runtime records agent runs, graph-like steps, retrieval hits, and final outcomes in DB trace tables.
- Public agent messages now run through a required LangGraph decision graph.
- Deterministic tools are available and traced for item search, item detail, item images, customer profile, orders, draft orders, handoff recommendation, and draft inquiry creation.
- Agent orchestration/tools live in `src/domains/agent`; customer sessions and public thread persistence remain in `src/domains/customer`.
- Structured agent decision validation is implemented in the LangGraph final decision path.
- Public customer messages enqueue DB-backed message processing jobs.
- One-shot message worker can claim and complete pending message jobs.
- Business inbox can generate persisted thread summaries and suggested replies.
- OpenAPI groups business profile, business items, Quick Answers, business documents, business inbox, agent settings, and public agent runtime under separate tags.
- Profile image, business logo, and business item image upload endpoints.
- Local file storage adapter for MVP uploads.
- Basic repositories for core, business, files, commerce, and identity.
- Changelog guard test.

## Current Database Schemas

- `core`: users, businesses, memberships, identities, password credentials, OTP, pending registration, reset tokens.
- `business`: business items, FAQs, documents, document indexing jobs, knowledge chunks, agent settings.
- `files`: files, file links.
- `commerce`: customers, customer sessions, customer channel identities, message threads, messages, message processing jobs, thread summaries, suggested replies, draft orders, orders, order items, agent runs, agent run steps, agent retrieval hits, agent tool calls.
- `commerce.draft_orders` includes chat review fields: thread link, customer note, rejection reason, rejected-by user, and rejected timestamp.
- Public chat order intent now pre-fills draft order items from active business item matches with quantity, current price, and review notes when possible.

## Known Gaps

- Alembic migration is still needed for business item extension fields in real databases.
- Rich LLM-written prose is still conservative and should be expanded with stronger evals before broad production use.
- Draft order extraction is deterministic and review-first; it does not confirm availability, inventory, delivery, or final order details.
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
- Remember anonymous public customers with the `myanmyan_customer_session` HttpOnly cookie.
- Reuse one active public thread per anonymous customer session per agent, Messenger-style.
- Ask for customer name plus phone/email only through a non-blocking prompt on handoff/order intent.
- End customers are not business users.
- Use `open`, `waiting_for_staff`, and `resolved` as thread lifecycle states.
- Use `active` and `paused` as thread agent modes.
- Keep one document row across re-uploads; previous source files remain linked as versions and the latest file is current.
- Implement document indexing metadata and DB job lifecycle before pgvector/RAG.
- The agent may create draft inquiries from order intent, but final order confirmation stays with the business owner or staff.
- Use LangSmith as an optional production debugging tool for LangGraph/LangChain, while keeping sanitized DB traces as the durable app-owned audit trail.
- Keep item truth tool-backed even when item chunks are added later; vector search may discover candidates but must not be trusted for current price, options, or availability.
- Exact Quick Answers still win before document RAG retrieval.
- Current item price, availability, options, and images must come from tools, not stale vector text.

## Verification Snapshot

Latest known full suite:

```text
uv run pytest
87 passed
```

Re-run tests after any code changes.

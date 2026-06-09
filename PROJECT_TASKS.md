# Myan Myan Project Tasks

This file tracks the project breakdown, dependencies, and parallelizable work.

## Legend

- `blocked`: cannot start until dependency is complete.
- `ready`: can be worked on now.
- `in_progress`: currently active.
- `done`: completed enough for current MVP.

## Current Task Order

1. `done` Extend business item schema for Myanmar SMB item types.
2. `done` Add Quick Answer starter templates.
3. `done` Add Quick Answer API routes and service.
4. `done` Add resource-owned document file upload API.
5. `done` Add agent settings and owner preview API.
6. `done` Add public agent anonymous session, single thread, and messages.
7. `done` Add business owner inbox APIs for public threads.
8. `done` Add handoff state transitions.
9. `done` Add document indexing metadata and worker flow.
10. `done` Add draft order/inquiry creation from chat.
11. `done` Add production AI observability foundation.
12. `done` Add pgvector/RAG document chunks and retrieval foundation.
13. `done` Connect public runtime to RAG retrieval and app-owned trace records.
14. `done` Add LangGraph node orchestration and deterministic app-owned tools.
15. `done` Add structured LLM response generation inside the graph.
16. `done` Add worker jobs for richer agent response.
17. `done` Add thread summaries and suggested replies.
18. `done` Add richer draft-order extraction from conversations.
19. `ready` Add OTP rate limiting.

## Task Details

### 1. Business Item Schema Extension

Status: `done`

Goal:

- Support common Myanmar SMB categories without building separate systems.

Fields to add:

- `item_type`: `food`, `bakery`, `clothing`, `phone`, `service`, `other`.
- `availability_mode`: `available`, `limited`, `ask_shop`, `out_of_stock`.
- `requires_owner_confirmation`: boolean.
- `options_json`: flexible JSON for sizes, colors, flavors, storage, warranty, duration, service area, etc.

Dependencies:

- Requires explicit migration approval before creating Alembic revision.

Tests:

- Repository stores and returns item type/options.
- API create/list/update returns new fields.
- Validation rejects unsupported item type and availability mode.

Remaining:

- Generate and apply Alembic migration after explicit approval.

### 2. Quick Answer Starter Templates

Status: `done`

Goal:

- Business owners can fetch static starter Quick Answer templates before saving real knowledge entries.

Behavior:

- Endpoint is business-scoped and authenticated.
- Returns English and Unicode Myanmar text.
- Supports optional item type filtering.
- Does not create `faq_entries` rows.

### 3. Quick Answer API

Status: `done`

Goal:

- Business owners can add, edit, sort, deactivate, delete, and list Quick Answers.

Dependencies:

- Business access checks already available in business service patterns.

Parallelizable:

- Can be implemented in parallel with document API after shared business access helpers are stable.

### 4. Resource-Owned Document File Upload

Status: `done`

Goal:

- Business owners can create document metadata and upload a source file without a generic public file upload API.

Behavior:

- Public uploads stay resource-owned.
- Document source files use `entity_type="business_document"` and `purpose="source"`.
- Price lists, menus, and catalogs uploaded as documents are import/reference sources only and do not create Items automatically.

### 5. Agent Settings And Owner Preview

Status: `done`

Goal:

- Business owners can configure the support agent, activate/pause it, copy a public slug, and preview answers before public launch.

Behavior:

- Route prefix is `/api/v1/businesses/{business_id}/agent-settings`.
- Preview is non-mutating and does not create public customer sessions, threads, messages, or orders.
- Public customer runtime routes are separate future work.

### 6. Public Agent Runtime

Status: `done`

Goal:

- Public customers can chat anonymously with one reusable thread per agent.

Behavior:

- Active public agents are resolved by `public_slug`.
- Anonymous customers are remembered with the `myanmyan_customer_session` HttpOnly cookie.
- One session has one reusable thread per agent.
- Message responses use exact Quick Answer match or the configured fallback.
- Name plus phone/email prompt is non-blocking and only appears on handoff/order intent.

### 7. Business Owner Inbox APIs

Status: `done`

Goal:

- Business owners and staff can list public threads, open one thread, and see stored messages.
- Supports pagination, status filtering, and needs-staff/newest sorting.
- Staff replies create visible thread messages.

Dependencies:

- Public runtime now stores customer sessions, threads, and messages.

### 8. Handoff State Transitions

Status: `done`

Goal:

- Stop auto-replies for a public thread and let staff reply manually.
- Fallback sets `status=waiting_for_staff` and `agent_mode=paused`.
- Paused public threads accept new customer messages and reply with the configured handoff message.
- Resolved threads reopen when the same customer sends another message.

Dependencies:

- Message threads and messages exist.

### 9. Document Indexing Metadata And Worker Flow

Status: `done`

Goal:

- Business owners can upload knowledge docs and see indexing state.

Fields likely needed:

- `current_file_id`
- `current_file_version`
- `indexing_status`: `not_uploaded`, `pending`, `indexing`, `indexed`, `failed`
- `indexed_at`
- `indexing_error`
- `document_indexing_jobs` stores DB-backed worker jobs.

Dependencies:

- File upload/storage adapter exists.
- One-shot document worker validates the latest source file and marks indexing state.
- Failed jobs auto-retry up to three attempts; manual retry creates a fresh job.

### 10. Draft Orders/Inquiries

Status: `done`

Goal:

- Agent can create drafts; business owner confirms or rejects.
- Public order/booking intent creates a zero-total customer inquiry draft linked to the thread.
- Business Orders APIs list/detail/confirm/reject draft inquiries.

Dependencies:

- Message threads and customer identity exist.
- Rich extraction of exact requested items, sizes, colors, services, and prices remains future work.

### 11. Production AI Observability Foundation

Status: `done`

Goal:

- Prepare production-grade debugging before adding full LangGraph/RAG behavior.

Behavior:

- Backend errors continue through Sentry-compatible monitoring.
- LangSmith can be enabled with environment configuration for LangChain/LangGraph traces.
- App-owned DB trace tables store durable, sanitized run, step, retrieval, and tool-call metadata.
- Trace payload helpers redact secrets, OTPs, passwords, tokens, cookies, and API keys.

### 12. Pgvector/RAG Document Retrieval Foundation

Status: `done`

Goal:

- Let the agent use indexed active documents as searchable knowledge.

Dependencies:

- Document upload, indexing metadata, and worker job lifecycle exist.

Behavior:

- `business.knowledge_chunks` stores active/inactive source chunks.
- PostgreSQL uses pgvector-ready `vector(1536)` storage.
- SQLite tests use JSON embeddings.
- Document worker extracts supported text files, chunks, embeds, and replaces active document chunks on re-index.
- Repository retrieval is tenant-scoped and returns similarity scores.

### 13. Public Runtime RAG And Trace Integration

Status: `done`

Goal:

- Connect public agent messages to knowledge retrieval and `AgentTraceRepository`.

Dependencies:

- Pgvector/RAG document chunking and trace tables exist.

Behavior:

- Exact Quick Answer matching still wins first.
- Active document chunks can answer public messages after Quick Answer miss.
- Low/no retrieval falls back to handoff behavior.
- Public responses include `agent_trace_id`, `confidence`, and `outcome`.
- DB traces record run rows, exact-match/retrieval/fallback steps, retrieval hits, and final outcomes.

### 14. LangGraph Orchestration And Deterministic Tools

Status: `done`

Goal:

- Run public agent decisions through required LangGraph nodes and app-owned tools.

Dependencies:

- Public runtime RAG and trace integration exists.

Behavior:

- Graph nodes cover Quick Answer matching, intent classification, RAG retrieval, deterministic tool calls, and final decision.
- Tools cover item search, item detail, item images, customer profile, customer orders, draft orders, handoff recommendation, and draft inquiry tracing.
- Current item truth comes from DB tools.
- Agent orchestration and tools live under `src/domains/agent`.

### 15. Structured LLM Response Generation

Status: `done`

Goal:

- Add validated structured LLM decisions inside the existing LangGraph path.

Dependencies:

- LangGraph orchestration and deterministic tools are in place.

### 16. Worker Jobs

Status: `done`

Goal:

- Move slow work outside HTTP requests.

Jobs:

- Public message processing has DB-backed jobs and a one-shot worker.
- Document indexing has DB-backed jobs and a one-shot worker.
- Notifications remain future work.

### 17. Summaries And Suggested Replies

Status: `done`

Goal:

- Store generated summaries and suggested replies for owner/staff review.

Dependencies:

- Message threads/messages must exist.

### 18. Rich Draft-Order Extraction

Status: `done`

Goal:

- Parse requested item, size, color, quantity, service details, and notes from conversations into draft order fields.

Behavior:

- Public order intent can prefill active matched item, quantity, current item price, line total, and review notes.
- Unmatched order intent still creates a generic customer inquiry draft.
- Staff must still confirm availability and final order details.

### 19. OTP Rate Limiting

Status: `ready`

Goal:

- Add rate limits for registration OTP and password reset OTP requests.

## Parallel Work Guidance

- Frontend UI/UX design can run in parallel with backend schema planning.
- Quick Answer API and document metadata API can run in parallel if they touch separate files.
- Agent setup should wait until the business knowledge model is stable.
- Customer sessions and message threads should be designed together.
- Worker jobs should wait until message/document state models exist.

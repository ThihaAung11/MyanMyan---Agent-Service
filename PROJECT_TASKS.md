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
6. `ready` Add document indexing metadata and worker flow.
7. `ready` Add customer session schema for public web agent.
8. `blocked` Add message threads/messages schema and routes.
9. `blocked` Add handoff state transitions.
10. `blocked` Add draft order/inquiry creation from chat.
11. `blocked` Add worker jobs for agent response.
12. `blocked` Add thread summaries and suggested replies.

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

### 6. Document Indexing Metadata And Worker Flow

Status: `ready`

Goal:

- Business owners can upload knowledge docs and see indexing state.

Fields likely needed:

- `file_id`
- `indexing_status`: `pending`, `indexed`, `failed`
- `indexed_at`
- `indexing_error`

Dependencies:

- File upload/storage adapter exists.
- Worker/indexing implementation later.

### 7. Customer Sessions

Status: `ready`

Goal:

- Public web agent remembers anonymous/returning customers simply.

Likely table:

- `customer_sessions`

Fields:

- `business_id`
- `customer_id` nullable
- `anonymous_id`
- `channel`
- `last_seen_at`

### 8. Message Threads And Messages

Status: `blocked`

Goal:

- Store customer conversations, agent replies, staff replies, and system events.

Likely tables:

- `message_threads`
- `messages`

### 9. Human Handoff

Status: `blocked`

Goal:

- Stop auto-replies when customer asks for human, confidence is low, or action is risky.

Dependencies:

- Message threads must exist.

### 10. Draft Orders/Inquiries

Status: `blocked`

Goal:

- Agent can create drafts; business owner confirms or rejects.

Dependencies:

- Message threads and customer identity must exist.
- Draft order tables already exist but likely need request/availability details for clothes/services.

### 11. Worker Jobs

Status: `blocked`

Goal:

- Move slow work outside HTTP requests.

Jobs:

- Message processing.
- Document indexing.
- Thread summarization.
- Notifications.

### 12. Summaries And Suggested Replies

Status: `blocked`

Goal:

- Store generated summaries and suggested replies for owner/staff review.

Dependencies:

- Message threads/messages must exist.

## Parallel Work Guidance

- Frontend UI/UX design can run in parallel with backend schema planning.
- Quick Answer API and document metadata API can run in parallel if they touch separate files.
- Agent setup should wait until the business knowledge model is stable.
- Customer sessions and message threads should be designed together.
- Worker jobs should wait until message/document state models exist.

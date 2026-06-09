# Myan Myan Project Spec

This file is the permanent product and architecture memory for the project. Keep decisions and rejected approaches here so future agents do not re-litigate settled choices.

## Product Summary

Myan Myan is a web platform that helps businesses launch their own customer support agent. Businesses can add items, services, FAQs, and documents as knowledge, then share a public agent link with customers. Customers can ask questions, request item or service availability, submit order inquiries, and get help from the agent or a human when needed.

## Target Users

- Business owners who set up the business, items, knowledge, and agent.
- Business staff who reply to customers and manage conversations.
- End customers who chat with the web agent.
- Future platform admins who manage platform-level operations.

## Current MVP Scope

1. Business owner auth.
2. Business setup.
3. Business items and services.
4. FAQs and document knowledge.
5. One-click web agent launch.
6. Customer web chat.
7. Human handoff.
8. Draft order or inquiry creation.
9. Business owner confirmation.
10. Thread summary and suggested replies.

## Core User Stories

### Business Owner Auth

- As a business owner, I can register with email, password, and full name.
- As a business owner, I can verify my email with an OTP code.
- As a business owner, I can log in.
- As a business owner, I can reset my password if I forget it.
- As a business owner, I can stay logged in after authentication.
- As a business owner, I can see friendly errors for invalid login, invalid OTP, or expired OTP.

### Business Setup

- As a business owner, I can create and edit my business profile.
- As a business owner, I can upload my profile image and business logo.
- As a business owner, I can choose timezone and default language.
- As a business owner, I can use English `en` or Burmese `my`.
- As a business owner, I can see whether setup is complete or missing required information.

### Items And Services

- As a business owner, I can add, edit, delete, deactivate, and list business items.
- As a business owner, I can choose whether an item is `food`, `bakery`, `clothing`, `phone`, `service`, or `other`.
- As a business owner, I can add name, description, price, currency, image, status, and simple options.
- As a business owner, I can list items with pagination/lazy loading.
- As a business owner, I can see an empty state when there are no items yet.
- As a customer, I can ask about items, services, prices, options, and availability.

### Clothes And Stock Handling

- As a business owner selling clothes, I can add size options such as `S`, `M`, `L`, `XL`.
- As a business owner selling clothes, I can add color options.
- As a business owner, I do not need to maintain exact stock for every size and color in MVP.
- As a business owner, I can choose simple availability: `available`, `limited`, `ask_shop`, or `out_of_stock`.
- As a business owner, I can require owner confirmation before an order is final.
- As a customer, I can ask whether a size or color is available.
- As the agent, I must not promise exact stock unless confirmed by the business owner.

### Food, Bakery, Phone, And Services

- Bakery/cake items may include flavor, size, custom message, preorder requirement, preorder notice, and delivery availability.
- Food items may include portion size, spice level, add-ons, available time, and delivery availability.
- Phone items may include brand, model, storage, condition, warranty, and color.
- Service items may include duration, service area, booking requirement, and availability note.
- For MVP, these should be simple options, not separate complex systems.

### FAQs

- As a business owner, I can add, edit, sort, deactivate, and delete FAQs.
- As a business owner, I can mark FAQs active or inactive.
- As a business owner, I can start from Quick Answer templates in English and Burmese.
- As a business owner, I can manage saved Quick Answers as active agent knowledge.
- As the agent, I can use active FAQs as knowledge.

### Documents

- As a business owner, I can upload documents for agent knowledge.
- As a business owner, I can add title and description.
- As a business owner, I can upload price lists, menus, and catalogs as reference/import source files.
- As a business owner, I can see upload and indexing status.
- As a business owner, I can retry failed document indexing.
- As a business owner, I can upload a newer source file while preserving previous file versions.
- As a business owner, I can deactivate documents.
- As the system, document uploads do not automatically create Business Items until a reviewed import flow exists.
- As the agent, I can use indexed active documents as knowledge.

### Agent Setup

- As a business owner, I can set up the customer support agent with one click.
- As a business owner, I can see agent status: `not_configured`, `active`, `paused`, `needs_setup`.
- As a business owner, I can configure greeting, fallback, and handoff messages.
- As a business owner, I can preview the agent before public launch.
- As a business owner, I can get and copy a public agent link launched by Myan Myan.
- As a business owner, I can activate or pause the agent.
- As the system, owner preview does not create customer sessions, threads, messages, or orders.
- Advanced AI/provider settings are hidden from MVP users.

### Customer Identity

- As an end customer, I can start chatting without creating an account.
- As an end customer, I can ask questions anonymously.
- As an end customer, I can provide my name when useful.
- As an end customer, I can provide phone or email when follow-up is needed.
- As an end customer, I can continue a conversation if the system recognizes my browser/session.
- As the system, customer identity progresses through: anonymous visitor, named customer, contactable customer, returning customer.
- As the system, one anonymous customer session has one reusable thread per public agent.
- As the system, anonymous customers are remembered by an HttpOnly browser cookie.
- As the system, name plus phone/email is requested only through a non-blocking prompt on handoff or order intent.
- Customers are not stored in `core.users`; they belong in `commerce.customers`.

### Inbox And Human Handoff

- As a business owner or staff member, I can list customer threads.
- As a business owner or staff member, I can open a thread and view messages.
- As a business owner or staff member, I can reply manually.
- As a business owner or staff member, I can filter and sort inbox threads.
- As a business owner or staff member, I can see thread status: `open`, `waiting_for_staff`, `resolved`.
- As a business owner or staff member, I can see whether agent mode is active or paused.
- As a business owner or staff member, I can pause agent replies for a thread and return a thread to agent mode.
- Human handoff must stop auto-replies until returned to agent mode.
- Agent fallback automatically moves a thread to `waiting_for_staff` and pauses agent replies.
- Resolved threads reopen if the same customer sends another message.

### Agent Assistance

- As a business owner or staff member, I can request a suggested reply.
- As a business owner or staff member, I can edit and send a suggested reply.
- As a business owner or staff member, I can request and read a thread summary.

### Draft Orders And Inquiries

- As the agent, I can create a draft order or inquiry from a customer conversation.
- As the agent, I cannot confirm a final order by itself.
- As the system, an order or booking intent in public chat can create a draft inquiry linked to the thread.
- As the system, if the customer names a known active business item, I can prefill the draft item, quantity, current item price, and review notes.
- As a business owner, I can review requested item, size, color, service details, customer note, and customer contact if provided.
- As a business owner, I can confirm availability, reject the request, edit details, or confirm the draft order.
- Confirmed orders must be separate from draft orders.

## Architecture Decisions

- Use a modular monolith backend with one API process and one worker process.
- Use versioned API routes under `/api/v1`.
- Use SQLAlchemy ORM and Alembic.
- Use Pydantic for API contracts.
- Use PostgreSQL-compatible schemas: `core`, `files`, `business`, `commerce`.
- Keep business logic in domains and technical integrations in infrastructure.
- Keep agent orchestration and deterministic agent tools in `src/domains/agent`.
- Keep customer sessions, public threads, and public message persistence in `src/domains/customer`.
- Use UUID-shaped string IDs for now, not native PostgreSQL UUID columns, until a separate migration plan is made.
- Use async SQLAlchemy runtime with asyncpg.
- Keep Supabase PgBouncer-safe asyncpg settings in DB session setup.
- Use email OTP for account creation and forgot-password flows.
- Store OTP values and reset tokens as hashes only.
- Use resource-owned public upload endpoints while keeping generic file tables internally.
- Do not expose a generic public `/api/v1/files` upload endpoint for MVP.
- Keep owner/admin agent configuration under `/api/v1/businesses/{business_id}/agent-settings`.
- Keep public customer agent runtime separate from owner/admin agent settings.
- Use one active public thread per anonymous customer session per agent, Messenger-style.
- Use a DB-backed one-shot worker for document indexing metadata before adding pgvector/RAG retrieval.
- Keep document re-uploads as versions on one document row; the latest source file is current.
- Use Sentry-compatible monitoring for backend errors and performance.
- Use LangSmith for LangChain/LangGraph trace inspection only when explicitly enabled by environment configuration.
- Store production-critical agent audit data in app-owned DB trace tables; external trace tools are not the source of truth.
- Do not store secrets, OTPs, passwords, full prompts, or sensitive customer private data in agent trace payloads.
- Use `business.knowledge_chunks` as the unified RAG chunk table, with pgvector in PostgreSQL and JSON embeddings for SQLite tests.
- Treat document uploads as extractable knowledge only for supported text formats first: `text/plain`, `text/markdown`, `text/csv`, and `application/json`.
- Use deterministic fake embeddings for tests/local development and configurable OpenAI/LangChain embeddings for production.

## Decisions Rejected

- Reject building a full inventory system for MVP. Use simple availability and owner confirmation instead.
- Reject exact size/color stock tracking for MVP. It is too much manual work for small businesses.
- Reject forced customer login for MVP. Start anonymous, then ask for name/contact when needed.
- Reject storing end customers in `core.users`. Use `commerce.customers`.
- Reject separate item systems for bakery, food, clothing, phones, and services. Use one flexible item model with type and options.
- Reject letting the agent confirm final orders. The business owner must confirm.
- Reject treating extracted item/variant/pricing details as final truth. Draft extraction can prefill review fields, but staff must confirm availability and final order details.
- Reject putting business logic or DB queries in FastAPI routes.
- Reject automatically turning uploaded price lists, menus, or catalogs into Items without a reviewed import workflow.
- Reject adding pgvector/RAG before document status and worker lifecycle are stable.
- Reject relying only on LangSmith or any external vendor trace store for production debugging and audit.

## Current Schema Coverage

Covered:

- Owner auth and password credentials.
- Pending registration and OTP.
- Business profiles and memberships.
- Business items with item type, availability mode, owner confirmation, and flexible options.
- Business-scoped Quick Answer templates.
- Business-scoped Quick Answer create/list/update/deactivate API.
- FAQ entries.
- Business document metadata and source file upload.
- Document indexing metadata, retry, source version tracking, and DB-backed indexing jobs.
- Agent settings with status, public slug, owner preview, and activate/pause controls.
- Files and file links.
- Customers.
- Customer sessions.
- Message threads and messages.
- Business inbox list/detail, staff reply, resolve, and return-to-agent APIs.
- Human handoff state transitions.
- Draft orders and confirmed orders.
- Chat-origin draft inquiries linked to message threads.
- Business draft order list/detail/confirm/reject APIs.
- Agent trace tables for runs, steps, retrieval hits, and tool calls.
- Document text extraction, chunking, embedding, and tenant-scoped retrieval for supported text document types.
- Public agent runtime uses exact Quick Answers first, then active document RAG retrieval, then fallback/handoff.
- Public agent message responses include `agent_trace_id`, `confidence`, and `outcome`.
- Public agent messages run through a required LangGraph orchestration path.
- Deterministic app-owned tools load current item, image, customer, order, draft-order, handoff, and draft-inquiry truth.
- LangGraph final decisions use validated structured output.
- Public customer messages create DB-backed message processing jobs.
- Business inbox supports generated thread summaries and suggested replies.

Partially covered:

- Business item extension is implemented in code/model/API, but real databases still need an Alembic migration.
- Rich LLM-written prose is still conservative; structured decision validation exists and defaults to deterministic local behavior unless a chat provider is configured.

Missing:

- Thread summaries.
- Rich draft-order extraction from conversations.

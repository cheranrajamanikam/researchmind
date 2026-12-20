# Phase 1 Acceptance Criteria — Foundation & Walking Skeleton

## 1. Workflow State Machine & 8 Checkpoints
- **Given** a newly created project, **When** its workflow state is fetched, **Then** it is in `draft_brief` with 8 ordered checkpoints (`brief_confirmed`, `topic_selected`, `search_plan_approved`, `screening_complete`, `corpus_frozen`, `extraction_reviewed`, `outline_approved`, `survey_accepted`) all pending.
- **Given** a project in `draft_brief`, **When** a client attempts to advance directly to `topic_selected` or any later checkpoint, **Then** the API returns HTTP `409` with the standard error envelope containing `code: "ILLEGAL_TRANSITION"`.
- **Given** a project in `draft_brief`, **When** the user submits checkpoint `brief_confirmed` with a non-empty rationale and artifact version, **Then** a `Decision` row and a `workflow_transitions` row are recorded atomically, and the project advances to `brief_confirmed`.
- **Given** a server restart, **When** the project workflow is fetched again, **Then** its state and transition history persist unchanged.
- **Given** a checkpoint request missing rationale or user confirmation, **When** submitted, **Then** the API rejects it with `422` and does not advance state.

## 2. LLM Provider Abstraction & Router
- **Given** Ollama is selected (default), **When** `generate`, `embed`, or `health` is called, **Then** existing grounded Q&A, extraction, and retrieval behavior remains unchanged and returns `{provider: "ollama", model: ...}` metadata.
- **Given** Gemini is selected with `cloud_enabled=true` and `project.local_only=false`, **When** a mocked Gemini endpoint returns `200`, **Then** response text/JSON/embeddings are parsed and a row is inserted into `llm_calls` with `provider="gemini"`, model, task, chunk hashes, usage, latency, and `status="ok"`.
- **Given** Gemini returns `401`, **When** routed, **Then** `AuthError` is raised with NO silent fallback to Ollama.
- **Given** Gemini returns `429` (with `Retry-After`) or `500` or times out, **When** routed with fallback enabled, **Then** retries apply backoff+jitter and only fall back to local Ollama when permitted; never silently fall back local→cloud.
- **Given** Gemini returns malformed JSON on structured output, **When** parsed, **Then** the router attempts repair once and otherwise raises `InvalidResponse` with a clear message.
- **Given** Gemini returns a safety-blocked response, **When** parsed, **Then** `SafetyBlocked` is raised with a clear message and no fabricated output.

## 3. Privacy Gate & Key Handling
- **Given** `cloud_enabled=false` (default) OR `project.local_only=true`, **When** any code path calls `assert_cloud_allowed(project)` or routes to Gemini, **Then** `PrivacyBlocked` is raised (`403`) BEFORE any HTTP request leaves the process, and a blocked row is recorded in `llm_calls`.
- **Given** a user saves a Gemini API key via Settings, **When** settings, diagnostics, logs, or API responses are inspected, **Then** the raw key never appears anywhere; only a masked suffix (last 4 chars) is returned.
- **Given** default settings, **When** a user creates a project, confirms a brief, uploads a paper, and asks a question with all non-localhost outbound connections blocked, **Then** zero outbound connection attempts occur.
- **Given** `llm_calls` contains entries, **When** exported as CSV from Settings, **Then** prompts are excluded unless debug logging is explicitly enabled.

## 4. Embedding Versioning
- **Given** chunks are embedded with `(ollama, nomic-embed-text)`, **When** the active embedding provider or model changes, **Then** existing chunks are marked `embedding_stale=true` and semantic search never mixes vectors from different `(provider, model)` pairs.
- **Given** stale chunks exist, **When** the user triggers re-embed, **Then** a persisted background `Job` updates chunks with progress tracking and clears `embedding_stale`.

## 5. Persistent Job System & SQLite Concurrency
- **Given** a background job is enqueued, **When** queried via `/api/jobs` or `/api/jobs/{id}`, **Then** its persisted DB state (`queued|running|succeeded|failed|cancelled`), progress, stage, and detail are returned.
- **Given** a running job receives cancel, **When** its next checkpoint executes, **Then** it transitions to `cancelled` without corrupting data.
- **Given** a job was left in `queued|running` at shutdown/crash, **When** the server restarts, **Then** unfinished jobs are resumed cleanly.
- **Given** concurrent jobs and API writes hit SQLite, **Then** WAL mode + busy-timeout + single-writer lock prevent `database is locked` failures.

## 6. Error Envelope & Global Error Boundary
- **Given** any API error (`4xx` or `5xx`), **When** returned by FastAPI, **Then** the JSON body conforms to `{code, message, hint, retryable, request_id}` (and preserves `detail` string for backwards compatibility during migration, or frontend reads both).
- **Given** an unexpected rendering error occurs in React, **Then** the global ErrorBoundary renders a calm recovery UI with no raw stack trace.

## 7. Walking Skeleton UI
- **Given** a signed-in user, **When** they create a project → pick 1 domain → confirm brief → generate mock/real topic list → select topic, **Then** checkpoints 1 and 2 are recorded in the Decision Log and persist across reload.
- **Given** cloud LLM is enabled in Settings, **Then** a persistent visible banner warns that paper excerpts may be sent to Google, each project has a `local_only` toggle, each answer displays provider/model, and a global Jobs tray shows active/recent jobs.

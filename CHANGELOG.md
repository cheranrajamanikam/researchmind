# Changelog

## 1.1.0 (feat/research-paper-workflow)

### Added
- **Phase 1 (Foundation & Walking Skeleton):**
  - Human-in-control workflow state machine (`backend/app/services/workflow/`) with 8 explicit checkpoints, atomic Decision-log recording, and `409 ILLEGAL_TRANSITION` guards.
  - Task-aware LLM provider abstraction (`backend/app/services/llm/`) supporting local Ollama (default) and optional Google Gemini (`google-genai` SDK >= 3.8.0, no hardcoded model names), retries with backoff/jitter, repair-once structured JSON, strict fallback rules (never silent local→cloud or auth fallback), and `<untrusted_data>` prompt-injection delimiters.
  - Privacy gate `assert_cloud_allowed(project)`, per-project `local_only` switch, `llm_calls` privacy ledger with CSV export, and masked API key handling (`keyring` with `data/.gemini_key` fallback).
  - Embedding versioning (`embedding_provider`, `embedding_model`, `embedding_stale`) preventing cross-model vector mixing, plus background re-embed job.
  - Persistent DB-backed job system (`backend/app/services/jobs.py`) with cooperative cancel, resume, crash recovery, and single-writer SQLite WAL discipline.
  - Unified JSON error envelope `{code, message, hint, retryable, request_id}` + `X-Request-ID` header + React `ErrorBoundary`.
  - Global Jobs tray, persistent Cloud LLM active banner, provider/model badges on answers, and walking-skeleton `/workflow` page.
- **Phase 2 (Research Brief Wizard & Taxonomy):**
  - Versioned taxonomy (`backend/app/data/taxonomy/v1.json`) with 12 domains validated by `schema.json` (`jsonschema`).
  - Per-user custom taxonomy nodes (`user_taxonomy_nodes`) without mutating shipped taxonomy.
  - Versioned `ResearchBrief` with multi-domain interdisciplinary flag, explicit skips, autosave, optimistic-locking version conflict (`409 BRIEF_VERSION_CONFLICT`), version diff, AI "Suggest options" (opt-in click only), and Checkpoint 1 confirmation.
- **Phase 3 (Topic Suggestion & Matrix):**
  - Evidence-backed topic candidates from library gaps, contradictions, and optional online discovery; cold-start guard refuses to invent unsupported topics; rejection memory; user-weighted comparison matrix (no AI score); prior-work audit integration; Checkpoint 2 confirmation.
- **Phase 4 (Literature Survey Pipeline, Checkpoints 3–8):**
  - Search plan approval (CP3), screening with verbatim quote + bulk actions + PRISMA CSV export (CP4), SSRF-safe HTTPS allowlisted OA PDF fetcher (`pdf_fetch.py`), corpus freeze (CP5), 6-field structured paper cards with spot-check agreement (CP6), editable thematic outline (CP7), and section synthesis with unsupported flags & per-paragraph accept/edit/reject (CP8).
- **Phase 5 (Literature Graph):**
  - Corpus-only citation edges, quote-verified concept/method/dataset edges, `scikit-learn` semantic clustering with editable cluster labels, interactive SVG graph viewer, seminal/bridge lists, >500 node degradation guard, and GraphML/CSV/BibTeX exports.
- **Phase 6 (Writing Support & Accountability):**
  - Manuscript editor accepting ONLY human-authored or explicitly accepted/edited survey paragraphs, `authorship_ledger`, AI-use disclosure export (Markdown & LaTeX), Markdown/LaTeX/BibTeX/DOCX exports, pre-submission bundle, and `.md`/`.tex`/`.docx` draft citation checker.
- **Phase 7 (Productisation):**
  - Diagnostics API & UI (`/diagnostics`) with redacted JSON copy button, bundled synthetic sample project onboarding, upgraded `run.py --check`, `requirements-extras.txt`, `docs/FEATURE_STATUS.md`, and updated `README.md`.

# Changelog

## 1.2.1 (feat/lumineer-editorial-typography)

### Changed
- **Editorial 3-font typography upgrade:** Replaced the single handwriting fallback font with latin-only local `@fontsource-variable/newsreader@5.3.1` (`--font-display`, optical size + italic), `@fontsource-variable/plus-jakarta-sans@5.3.1` (`--font-sans`), and `@fontsource/ibm-plex-mono@5.3.2` (`--font-mono`, `400`/`500`/`600`) with metric-adjusted swap fallback faces under `.lm`.
- **Landing, nav, dashboard & inner-route hierarchy:** Italicized *literature.* in hero H1, high-opsz cropped footer wordmark, 12px uppercase mono eyebrows/step/gate labels, vertically aligned floating pill nav with AA contrast `color-mix()` muted ink tokens, palette-matched scrollbars, `tabular-nums` KPIs/gauges/axes, and serif reading measure (`17px/1.7`) with dense `13px` sans tables on inner routes.
- **Cascade fix:** Raised specificity on `.lm-pill.lm-eyebrow` and `.lm-pill.lm-mono` so pill badges retain `IBM Plex Mono`.

## 1.2.0 (feat/lumineer-ui)

### Added
- **Lumineer brand rename (`frontend/src/brand.ts`):** Renamed all user-visible strings, page titles, OG meta tags, favicon, and default export filenames from ResearchMind to **Lumineer** while keeping `RM_*` env vars, API routes, Python modules, and database filenames unchanged (`docs/ui/rename.md`).
- **Strict editorial design system (`frontend/src/lumineer/theme/`):** Warm Ivory + Forest Green palette only (9 allowed hexes, enforced by `palette-and-brand.test.ts`), scoped under `.lm` so legacy pages stay isolated.
- **10-section scroll-driven Landing Page (`frontend/src/lumineer/landing/LandingPage.tsx`):** Floating pill nav, kinetic hero with lazy WebGL lumen sphere (`HeroLumenScene`) and SVG fallback, audience strip, problem section, 9-step journey with human-decision gates, interactive sample citation demo, 8-checkpoint control showcase, 3 default-off privacy preview switches, sample literature graph, and giant cropped wordmark footer.
- **Lumineer Shell & Bento Dashboard (`frontend/src/lumineer/shell/`, `dashboard/`):** Single-row floating pill header (`Ctrl+K`, `aria-live` job announcer), Cognify-layout bento grid wired strictly to real API data (`overview`, `workflow`, `graph`, `decisions`), semicircular evidence coverage gauge, activity chart, lazy 3D literature map (`Graph3D`), stage progress bar, evidence balance, and AI-suggestion Accept/Dismiss rows writing to the Decision Log only on explicit Accept.
- **Reversible Cutover:** Switched default `uiMode` to `"lumineer"` while keeping `"legacy"` intact and 1-click selectable in **Settings → Appearance** (or via `VITE_RM_NEW_UI=false`).
- **Verification & Documentation:** Added `frontend/e2e/lumineer.spec.ts` (responsive screenshots across `1440x900`–`390x844` light & dark, axe-core zero serious/critical violations, WebGL-off fallback, reduced motion, CP1/CP2 Decision Log parity, fault injection, 10-iteration mode-toggle soak), `docs/ui/PERFORMANCE.md` (LCP `1596 ms`, CLS `0`, TTI `1069 ms`, main JS `124.54 kB` gzip vs `142.50 kB` baseline), updated `docs/ui/parity.md`, `docs/FEATURE_STATUS.md`, and `README.md`.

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

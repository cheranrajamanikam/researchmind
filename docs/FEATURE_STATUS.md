# Feature Status Matrix

Status legend: `verified-real` | `verified-mock` | `unverified` | `not-built` | `flagged-off`

| Feature | Status | Notes / Verification |
|---|---|---|
| Core Auth, Projects, Papers, Search (FTS5 + embeddings), Threads, Analysis | `verified-mock` | Existing 55 backend + 24 frontend tests pass (with FTS5 triggers restored in migration `0003`) |
| Workflow State Machine & 8 Checkpoints (Decision Log atomic writes) | `verified-mock` | `test_phase1_foundation.py` + `test_phase4_survey.py` |
| LLM Provider Abstraction & Router (Ollama + optional Gemini `google-genai`) | `verified-mock` | SDK `3.12.0` installed & signatures verified; error mapping (401/403/429/500/504/safety/empty), fallback, JSON repair-once tested with mocks; **live Ollama & Gemini API calls not verified in sandbox** |
| Privacy Gate (`cloud_enabled`, `local_only`), Key Masking & `llm_calls` Ledger | `verified-mock` | Verified zero outbound sockets under defaults; key masked to last 4; CSV export tested |
| Embedding Versioning & Re-embed Job | `verified-mock` | Cross-model vector mixing blocked; stale flag & re-embed tested |
| Persistent Job Queue, Cancel/Resume & Single-Writer SQLite WAL | `verified-mock` | Cancel, resume after simulated crash, and 6-thread concurrent writes tested |
| Unified Error Envelope & React ErrorBoundary | `verified-mock` | Envelope + `X-Request-ID` verified; UI compiles and renders |
| Research Brief Wizard & 12-Domain Taxonomy (`jsonschema`) | `verified-mock` | Schema validation, custom nodes, interdisciplinary flag, optimistic-locking `409`, diff, CP1 tested |
| Topic Suggestions, Cold-Start Guard, Rejection Memory & User-Weighted Matrix | `verified-mock` | Cold-start refusal, quote-backed candidates, rejection memory, user-weighted matrix, CP2 tested |
| Search Plan (CP3), Screening & PRISMA Export (CP4) | `verified-mock` | Approval gate, screening decisions, PRISMA CSV tested |
| SSRF-Safe Open-Access PDF Fetcher & Corpus Freeze (CP5) | `verified-mock` | HTTP, allowlist, private/loopback/link-local IPs, redirect, HTML, `%PDF-` magic, oversize all tested |
| Structured Paper Cards & Spot-Check Agreement (CP6) | `verified-mock` | Card generation & human agreement tested |
| Survey Outline (CP7), Synthesis & Accept/Edit/Reject Paragraphs (CP8) | `verified-mock` | Refuses CP8 with zero accepted; prompt-injection delimiters verified |
| Literature Graph (Citation, Semantic Clusters, Concept Edges) & Exports | `verified-mock` | Corpus-only citations, quote-verified concept edges, cluster rename, GraphML/CSV/BibTeX tested |
| Manuscript Editor, Authorship Ledger, Disclosure & Exports (MD/LaTeX/BibTeX/DOCX) | `verified-mock` | Unaccepted AI text blocked from import; disclosure policy note; DOCX (`PK` zip) & draft checker tested |
| Diagnostics Page & Sample Project Onboarding | `verified-mock` | Integrity check, migration head `0008`, redacted diagnostics, 4-paper sample onboarding |
| Live Ollama model calls (`qwen2.5:7b` / `nomic-embed-text`) | `unverified` | Sandbox HTTP proxy blocks `localhost:11434` (`403`) |
| Live Gemini API calls | `unverified` | No live API key used in automated tests (key pasted in chat was intentionally ignored and not stored) |
| Live OpenAlex / Semantic Scholar / arXiv queries | `unverified` | External network calls mocked in tests |
| Playwright headless E2E, axe-core a11y, responsive screenshots, fault & soak | `verified-mock` | `e2e/legacy-baseline.spec.ts` + `e2e/lumineer.spec.ts` pass in headless Chromium against real FastAPI + SQLite (mock Ollama on loopback); 0 serious/critical axe-core violations in light & dark |
| Lumineer rename, strict palette, Kalam fallback, 10-section landing page | `verified-mock` | `palette-and-brand.test.ts` (4/4), `landing.test.tsx`, `e2e/lumineer.spec.ts` (4 viewports `1440x900`–`390x844`, light & dark, WebGL-off fallback, LCP `1596 ms`, CLS `0`) |
| Lumineer shell, bento dashboard, lazy 3D literature map & reversible `uiMode` | `verified-mock` | `dashboard.test.tsx`, `e2e/lumineer.spec.ts` (real API counts, CP1/CP2 parity, 10-iteration mode-toggle soak, TTI `1069 ms`, main JS `124.54 kB` gzip) |
| Safari `backdrop-filter`, Firefox/Edge/macOS/Linux browsers, real-GPU 60 fps | `unverified` | Tested on headless Chromium on Windows only; real-hardware GPU FPS not benchmarked |
| Bradley Hand ITC commercial web license & cross-device availability | `unverified` | Not bundled; free `@fontsource/kalam` fallback bundled locally for devices lacking Bradley Hand ITC |
| Docker build (`docker-compose.yml`) | `unverified` | No Docker daemon in this environment |
| Optional extras (`sqlite-vec`, `sentence-transformers`, `ocrmypdf`, `pymupdf4llm`, `umap-learn`, `hdbscan`) | `flagged-off` | Documented in `backend/requirements-extras.txt`; graceful fallbacks active |
| LaTeX PDF compilation (`latexmk`/`tectonic`) | `unverified` | `.tex` and `.bib` export verified; no TeX binary invoked |

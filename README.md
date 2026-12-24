# Lumineer

*A local-first, human-in-control research-paper companion that shows the evidence and leaves the thinking to you.*

*(Formerly ResearchMind. Internal env-var prefixes `RM_*`, API routes `/api/*`, Python module paths, and the SQLite database file remain unchanged so existing workspaces open seamlessly with zero migration.)*

Lumineer helps researchers move from domain selection to a disclosed manuscript draft: pick domain(s), confirm a Research Brief, evaluate evidence-backed topic candidates, approve a search plan, screen papers, acquire OA PDFs, extract structured cards, draft a survey with backend-resolved quotes *(note: claim-level NLI verification arrives in M1; current survey support check is lexical only)*, explore the literature graph, write/accept paragraphs, run pre-submission checks, and export with an AI-use disclosure.

> **Important:** Lumineer reduces reading and synthesis burden — it does **not** replace reading the cited papers and does **not** guarantee correctness. Always verify passages, numbers, and venue AI-use policies before submission.

## Switching UI (Lumineer / Legacy)

The redesigned **Lumineer** interface is the default UI mode, with the previous interface kept intact and reversible in one click:

- **In the app:** Open **Settings → Appearance → Interface mode** and switch between `Lumineer` and `Legacy`.
- **Via environment variable (at build time):** Set `VITE_RM_NEW_UI=false` to default fresh browsers to `Legacy`.
- **Per browser:** Stored under `localStorage["rm_ui_mode"]`. Toggling modes never alters backend data, API routes, or your Decision Log.

## Design System

- **Palette (strict Warm Ivory + Forest Green only):**
  - Light: background `#F5F2EA`, surface `#FFFFFF`, ink `#243B32`, primary `#477A60`, soft `#D6E2D6`, muted `#7C8278`.
  - Dark: background `#151F1A`, surface `#202E26`, accent `#78B88C` (text derived from `#F5F2EA`).
  - All glass tints, borders, shadows, and focus rings are derived via opacity or `color-mix()`. Zero other hues are used in `frontend/src/lumineer/`.
- **Typography (3-font editorial stack, latin-only local `@fontsource`):**
  - Display & long-form reading: `Newsreader Variable` (`@fontsource-variable/newsreader@5.3.1`, optical size + normal/italic).
  - UI & body: `Plus Jakarta Sans Variable` (`@fontsource-variable/plus-jakarta-sans@5.3.1`, `wght`).
  - Metadata, eyebrows, citations, timestamps: `IBM Plex Mono` (`@fontsource/ibm-plex-mono@5.3.2`, weights `400`/`500`/`600`).
  - Zero CDN/third-party font requests; metric-adjusted fallback `@font-face` rules with `font-display: swap`.
- **Accessibility & Motion:** Supports OS and in-app **Reduce motion** and **Reduce transparency** toggles in **Settings → Appearance**. Solid fallbacks apply when `backdrop-filter` is unsupported or transparency is reduced.
- **Lazy 3D & WebGL fallback:** Three.js / React Three Fiber scenes (`HeroLumenScene`, `Graph3D`) are code-split and load only on demand when WebGL is available and reduced motion is off; devices without WebGL render static SVG/2D fallbacks with zero errors.
- **Honest branding:** See [docs/ui/rename.md](docs/ui/rename.md), [docs/ui/parity.md](docs/ui/parity.md), and [docs/ui/PERFORMANCE.md](docs/ui/PERFORMANCE.md).

## Core Design Rules

1. **Citations come from the backend, never the model.** Models only cite excerpt numbers; the backend resolves them to real paper/page/verbatim quotes. Insufficient evidence returns *insufficient evidence* with no citations.
2. **Human in control (8 explicit checkpoints).** No workflow stage advances without an explicit user action recorded in the Decision Log. AI-drafted text never enters the manuscript without explicit per-paragraph accept/edit/reject.
3. **Three separate privacy opt-ins (all OFF by default):**
   - **Cloud LLM (`RM_CLOUD_ENABLED`):** off by default. When enabled, tasks routed to Gemini send retrieved paper excerpts to Google unless the project is marked `local_only`.
   - **Online discovery (`RM_ONLINE_DISCOVERY`):** off by default. Sends short queries only (`<=100` chars) to OpenAlex, Semantic Scholar, and arXiv; writes a Search Receipt every run.
   - **Open-access PDF fetching (`RM_PDF_FETCH`):** off by default. HTTPS allowlisted OA hosts only with DNS/IP SSRF blocking, content-type and `%PDF-` magic checks, and size limits.
4. **No verdict language.** No novelty score, no "best topic" score, no AI-text detector. Rankings use only criteria weights set by the user.
5. **Untrusted-data prompt isolation.** Paper text and PDF metadata are wrapped in `<untrusted_data>` tags with instruction-isolation guards.

## Quick Start

Requires Python 3.11+ and Node 20+ (to build the frontend once).

```bash
# 1. Core backend dependencies (app starts with ONLY these)
pip install -r backend/requirements.txt

# 2. Optional extras (Gemini SDK, keyring, scikit-learn, python-docx, jsonschema, huey)
pip install -r backend/requirements-extras.txt

# 3. Local Ollama models (recommended default)
ollama pull qwen2.5:7b
ollama pull nomic-embed-text

# 4. Run diagnostics, tests, or launch
python run.py --check
python run.py --test
python run.py
```

Open <http://127.0.0.1:8000>. API documentation is at <http://127.0.0.1:8000/api/docs>.

## Environment Variables (see `.env.example`)

| Variable | Default | Purpose |
|---|---|---|
| `RM_LLM_PROVIDER` | `ollama` | Default provider (`ollama` \| `gemini`) |
| `RM_LLM_PROVIDER_<TASK>` | *(unset)* | Per-task override (`ANSWER`, `EXTRACTION`, `EMBED`, `DISCOVERY`, `JUDGE`, `BRIEF`, `TOPIC`, `SURVEY`) |
| `RM_OLLAMA_URL` | `http://localhost:11434` | Local Ollama server URL |
| `RM_ANSWER_MODEL` | `qwen2.5:7b` | Ollama chat/extraction model |
| `RM_EMBED_MODEL` | `nomic-embed-text` | Ollama embedding model |
| `GEMINI_API_KEY` | *(unset)* | Optional Gemini API key (prefer Settings UI / OS keyring) |
| `RM_GEMINI_MODEL` | *(unset)* | Gemini generation model (e.g. `<your-model>`) |
| `RM_GEMINI_EMBED_MODEL` | *(unset)* | Gemini embedding model (e.g. `gemini-embedding-001`) |
| `RM_CLOUD_ENABLED` | `false` | Master opt-in for cloud LLM calls |
| `RM_ONLINE_DISCOVERY` | `false` | Opt-in for short-query scholarly search |
| `RM_PDF_FETCH` | `false` | Opt-in for SSRF-safe OA PDF download |
| `RM_CONTACT_EMAIL` | *(unset)* | Polite-pool email for OpenAlex / Unpaywall |
| `RM_DEBUG_LOG_PROMPTS` | `false` | Store prompt text in `llm_calls` ledger (off by default) |

## Supported Taxonomy Domains (v1.0.0)

12 shipped domains validated by JSON Schema (`backend/app/data/taxonomy/v1.json`): Computer Science & AI, Healthcare & Medicine, Engineering, Physics, Biology & Life Sciences, Chemistry & Materials, Social Science, Economics & Finance, Law & Public Policy, Education, Environment & Climate, Humanities — plus user-added custom nodes stored separately in SQLite.

## Verification Status

See [docs/FEATURE_STATUS.md](docs/FEATURE_STATUS.md) for the exact per-feature status (`verified-mock` vs `unverified` vs `flagged-off`). Live Ollama, live Gemini, live scholarly APIs, Docker build, Playwright browser runs, and LaTeX compilation are honestly marked `unverified` where unavailable in this environment.

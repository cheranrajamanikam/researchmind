# Lumineer Progress Tracker

| Milestone | Status | Branch | Commits | Notes / Next Step |
|---|---|---|---:|---|
| M0 — Housekeeping | `done` | `feat/m0-housekeeping` | 5 | LICENSE, ruff/mypy, pre-commit, CI, Dependabot, `importorskip` guards, 60s signed PDF URLs, `evidence` table (`0009`), README honesty. Full suite: 89 backend + 31 frontend passed. `gh` CLI unavailable — PR pending manual merge. |
| M1 — Real claim verification | `pending` | — | 0 | `services/verify.py` (optional NLI + strict lexical), `claim_checks` table, UI per-claim badge |
| M2 — Real references & citation graph | `pending` | — | 0 | DOI/ref extraction, optional GROBID, rapidfuzz + networkx louvain, Crossref/OpenAlex check |
| M3 — Screening that works | `pending` | — | 0 | `screening_criteria`, per-criterion AI quote check, Cohen's kappa, PRISMA SVG |
| M4 — Real synthesis engine | `pending` | — | 0 | Theme clustering, evidence table, numbered claims, real compare/contrast, M1 check |
| M5 — Experiment design planner | `pending` | — | 0 | `experiment_plans`, corpus-derived feasibility, checklists, MD/LaTeX export |
| M6 — Documents | `pending` | — | 0 | Optional `pymupdf4llm`, `paper_tables`, `ocrmypdf`, GROBID/Crossref header, dedup |
| M7 — Real evaluation | `pending` | — | 0 | `backend/eval/real/` manifest, numeric QA generator, threshold calibration |
| M8 — Smaller wins | `pending` | — | 0 | What's new, zip bundle, Zotero CSL/BibTeX, citeproc-py, local API tokens, optional MCP |

Next step: Merge `feat/m0-housekeeping` into `main`, then start M1 (`feat/m1-claim-verification`).

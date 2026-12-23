# Rename Map: ResearchMind → Lumineer

All user-visible branding in the frontend is sourced from `frontend/src/brand.ts` (`NAME = "Lumineer"`, `SHORT_MARK = "L"`, `EXPORT_PREFIX = "lumineer"`).

## Renamed Surfaces (User-Visible)
| Location | Old | New |
|---|---|---|
| `frontend/index.html` | `<title>ResearchMind</title>` & `R` favicon | `<title>Lumineer — Illuminate the literature</title>`, meta/OG tags, palette-only lumen SVG favicon |
| `frontend/src/api/client.ts` | `"Cannot reach the ResearchMind server..."` | Uses `${NAME}` |
| `frontend/src/components/states.tsx` | `"Can't reach ResearchMind"` | Uses `${NAME}` |
| `frontend/src/layout/Sidebar.tsx` | `R` / `ResearchMind` | `${SHORT_MARK}` / `${NAME}` |
| `frontend/src/pages/Login.tsx` | `R` / `ResearchMind` (4 places) | `${SHORT_MARK}` / `${NAME}` |
| `frontend/src/pages/Library.tsx` | `researchmind-export.zip`, copy | `${EXPORT_PREFIX}-export.zip`, `${NAME}` |
| `frontend/src/pages/Evaluation.tsx` | `researchmind-eval-{id}.md` | `${EXPORT_PREFIX}-eval-{id}.md` |
| `frontend/src/pages/Search.tsx` | `"ResearchMind falls back..."` | Uses `${NAME}` |
| `frontend/src/pages/Settings.tsx` | `researchmind-export.zip`, copy (3 places) | `${EXPORT_PREFIX}-export.zip`, `${NAME}` |
| `frontend/src/pages/Upload.tsx` | copy (2 places) | Uses `${NAME}` |
| `README.md`, `docs/ui/*` | Updated at cutover (Stage 4) | `Lumineer` with compatibility notes |

## Intentionally Preserved Internal Identifiers (Rule 2 — Zero Breaking Changes)
- Environment variable prefixes: `RM_*` (e.g. `RM_LLM_PROVIDER`, `RM_CLOUD_ENABLED`, `RM_ONLINE_DISCOVERY`, `RM_PDF_FETCH`, `RM_OLLAMA_URL`, `RM_HOST`, `RM_PORT`).
- `localStorage` keys: `rm_token`, `rm_project`, `rm_theme`, `rm_ui_mode`, `rm_reduce_motion`, `rm_reduce_transparency`.
- Database filename & backend paths: `data/researchmind.db`, `backend/app/*`, API routes `/api/*`, Python package names, and `OpenAPI` schema title (frozen under Rule 1).
- Existing user data opens automatically with no migration needed.

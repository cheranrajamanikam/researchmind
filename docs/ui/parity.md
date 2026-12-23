# UI Parity Matrix (Legacy -> Lumineer Editorial UI)

Status: Updated at **Stage 4 cutover** (`feat/lumineer-ui`). Every row keeps its route, query params, deep links, shortcuts, and `data-testid` attributes. Both `e2e/legacy-baseline.spec.ts` (legacy mode) and `e2e/lumineer.spec.ts` (Lumineer mode) pass against the real FastAPI + SQLite backend.

| Legacy Route / Page | Key Actions & Shortcuts | Lumineer Location | Flag-Off (Legacy) | Parity Test |
|---|---|---|---|---|
| `/` (Unauth landing / Signed-in Overview) | Public landing before sign-in (Lumineer mode); signed-in Overview metrics, jobs, alerts | Unauth: `LandingPage` (`/`), `/login` for Sign In. Auth: `Dashboard` (`/` & `/dashboard`) | Intact (`SignIn`/`Overview`) | `landing.test.tsx`, `dashboard.test.tsx`, `e2e/lumineer.spec.ts`, `e2e/legacy-baseline.spec.ts` |
| `/dashboard` | Bento overview cards, real counts, gauge, activity chart, live literature map, AI suggestions | `Dashboard` (Overview pill tab) | Intact | `dashboard.test.tsx`, `e2e/lumineer.spec.ts` |
| `/workflow` | 8 checkpoints, rationale, approve gates | Workflow pill tab -> `/workflow` | Intact | `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/brief` | Multi-domain wizard, sublevels, skip, AI suggest, CP1 | Workflow tab / Pages -> `/brief` | Intact | `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/topics` | Generate, cold start, pin/edit/merge/reject, matrix, CP2 | Workflow tab / Pages -> `/topics` | Intact | `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/survey` | Search plan (CP3), screening/PRISMA (CP4), acquire (CP5), cards (CP6), outline (CP7), draft accept/edit/reject (CP8) | Workflow tab / Pages -> `/survey` | Intact | `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/graph` | Citation/concept layers, clusters, rename, exports | Dashboard Live map link / Insights -> `/graph` (+ lazy 3D preview on Dashboard) | Intact | `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/manuscript` | Accepted-only import, ledger, disclosures, MD/LaTeX/BibTeX/DOCX | Workflow tab / Pages -> `/manuscript` | Intact | `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/papers` | Library list/grid, filter, bulk, delete, reindex | Library pill tab -> `/papers` | Intact | `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/papers/:id` | PDF viewer, page jump, verbatim quote highlight | Library -> `/papers/:id` | Intact | `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/upload` | Drag-drop PDF upload, rejection reasons, queue | Header "Add papers" CTA -> `/upload` | Intact | `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/search` | `Ctrl+K` hybrid/keyword search, jump to viewer | `Ctrl+K` / Library -> `/search` | Intact | `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/projects`, `/projects/:id` | Create/edit/delete project, `local_only` toggle | Header project switcher / Pages -> `/projects` | Intact | `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/threads`, `/threads/:id` | Saved Q&A threads, citations, reading mode | Pages -> `/threads` | Intact | `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| Copilot drawer | Ask question, reading mode, provider/model badge | Dashboard "Suggest next step" / Pages -> `CopilotDrawer` | Intact | `smoke.test.tsx`, `dashboard.test.tsx` |
| Evidence drawer | Verbatim quotes, jump to page | Graph edge click -> `EvidenceDrawer` | Intact | `dashboard.test.tsx`, `e2e/lumineer.spec.ts` |
| `/evaluation` | Load samples, run eval, report export | Insights / Pages -> `/evaluation` | Intact | `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/extraction` | Two-pass agreement review (confirm/edit/reject) | Evidence pill tab -> `/extraction` | Intact | `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/diff` | Side-by-side paper comparison | Evidence / Pages -> `/diff` | Intact | `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/contradictions` | Tolerance slider, candidate conflicts | Evidence / Pages -> `/contradictions` | Intact | `smoke.test.tsx`, `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/references` | Find references, edit queries, save to reading list | Library / Pages -> `/references` | Intact | `smoke.test.tsx`, `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/reading` | Reading list status/notes | Library / Pages -> `/reading` | Intact | `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/receipts`, `/receipts/:id` | Search receipts inspection | Evidence / Pages -> `/receipts` | Intact | `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/prior-work` | Prior-work audit | Insights / Pages -> `/prior-work` | Intact | `smoke.test.tsx`, `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/gaps` | Candidate gap map | Insights pill tab -> `/gaps` | Intact | `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/numeric` | Numeric consistency check | Evidence / Pages -> `/numeric` | Intact | `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/reproducibility` | Reproducibility X-ray | Evidence / Pages -> `/reproducibility` | Intact | `smoke.test.tsx`, `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/overclaim` | Overclaim meter | Evidence / Pages -> `/overclaim` | Intact | `smoke.test.tsx`, `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/audit` | Citation audit | Evidence / Pages -> `/audit` | Intact | `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/prediction` | Prediction gate | Insights / Pages -> `/prediction` | Intact | `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/decisions` | Decision log + conflict alerts | Dashboard Accept / Pages -> `/decisions` | Intact | `smoke.test.tsx`, `dashboard.test.tsx`, `e2e/lumineer.spec.ts` |
| `/provenance` | Provenance document + AI marks + CSV/JSON | Pages -> `/provenance` | Intact | `smoke.test.tsx`, `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |
| `/settings` | Ollama/Gemini, 3 privacy opt-ins, key, ledger, **`uiMode` toggle**, reduce motion/transparency | Header Settings icon -> `/settings` | Intact | `e2e/lumineer.spec.ts` (10-iteration soak), `e2e/legacy-baseline.spec.ts` |
| `/diagnostics` | Health, flags, extras, sample project onboarding | Pages -> `/diagnostics` | Intact | `e2e/legacy-baseline.spec.ts`, `e2e/lumineer.spec.ts` |

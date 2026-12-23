# UI Parity Matrix (Legacy -> Lumineer Editorial UI)

Status: Updated for **Lumineer** in Stage 0. Every row keeps its route, query params, deep links, shortcuts, and `data-testid` attributes. All rows must map to a passing verification test before cutover.

| Legacy Route / Page | Key Actions & Shortcuts | Lumineer Location | Flag-Off (Legacy) | Parity Test |
|---|---|---|---|---|
| `/` (Unauth landing / Signed-in Overview) | Public landing before sign-in (Lumineer mode); signed-in Overview metrics, jobs, alerts | Unauth: `LandingPage` (`/`), `/login` for Sign In. Auth: `Dashboard` (`/` & `/dashboard`) | Intact (`SignIn`/`Overview`) | Pending Stage 4 |
| `/dashboard` | Bento overview cards, real counts, gauge, activity chart, live literature map, AI suggestions | `Dashboard` (Overview pill tab) | Redirects/renders Overview | Pending Stage 3/4 |
| `/workflow` | 8 checkpoints, rationale, approve gates | Workflow pill tab -> `/workflow` | Intact | Pending Stage 4 |
| `/brief` | Multi-domain wizard, sublevels, skip, AI suggest, CP1 | Workflow tab / All pages -> `/brief` | Intact | Pending Stage 4 |
| `/topics` | Generate, cold start, pin/edit/merge/reject, matrix, CP2 | Workflow tab / All pages -> `/topics` | Intact | Pending Stage 4 |
| `/survey` | Search plan (CP3), screening/PRISMA (CP4), acquire (CP5), cards (CP6), outline (CP7), draft accept/edit/reject (CP8) | Workflow tab / All pages -> `/survey` | Intact | Pending Stage 4 |
| `/graph` | Citation/concept layers, clusters, rename, exports | Dashboard Live map link / Insights -> `/graph` (+ lazy 3D toggle) | Intact | Pending Stage 3/4 |
| `/manuscript` | Accepted-only import, ledger, disclosures, MD/LaTeX/BibTeX/DOCX | Workflow tab / All pages -> `/manuscript` | Intact | Pending Stage 4 |
| `/papers` | Library list/grid, filter, bulk, delete, reindex | Library pill tab -> `/papers` | Intact | Pending Stage 4 |
| `/papers/:id` | PDF viewer, page jump, verbatim quote highlight | Library -> `/papers/:id` | Intact | Pending Stage 4 |
| `/upload` | Drag-drop PDF upload, rejection reasons, queue | Header "Add papers" CTA -> `/upload` | Intact | Pending Stage 4 |
| `/search` | `Ctrl+K` hybrid/keyword search, jump to viewer | `Ctrl+K` / Library -> `/search` | Intact | Pending Stage 4 |
| `/projects`, `/projects/:id` | Create/edit/delete project, `local_only` toggle | Header project switcher / All pages -> `/projects` | Intact | Pending Stage 4 |
| `/threads`, `/threads/:id` | Saved Q&A threads, citations, reading mode | All pages -> `/threads` | Intact | Pending Stage 4 |
| Copilot drawer | Ask question, reading mode, provider/model badge | Dashboard "Suggest next step" / All pages header -> `CopilotDrawer` | Intact | Pending Stage 4 |
| Evidence drawer | Verbatim quotes, jump to page | Graph node click / header -> `EvidenceDrawer` | Intact | Pending Stage 4 |
| `/evaluation` | Load samples, run eval, report export | Insights / All pages -> `/evaluation` | Intact | Pending Stage 4 |
| `/extraction` | Two-pass agreement review (confirm/edit/reject) | Evidence pill tab -> `/extraction` | Intact | Pending Stage 4 |
| `/diff` | Side-by-side paper comparison | Evidence / All pages -> `/diff` | Intact | Pending Stage 4 |
| `/contradictions` | Tolerance slider, candidate conflicts | Evidence / All pages -> `/contradictions` | Intact | Pending Stage 4 |
| `/references` | Find references, edit queries, save to reading list | Library / All pages -> `/references` | Intact | Pending Stage 4 |
| `/reading` | Reading list status/notes | Library / All pages -> `/reading` | Intact | Pending Stage 4 |
| `/receipts`, `/receipts/:id` | Search receipts inspection | Evidence / All pages -> `/receipts` | Intact | Pending Stage 4 |
| `/prior-work` | Prior-work audit | Insights / All pages -> `/prior-work` | Intact | Pending Stage 4 |
| `/gaps` | Candidate gap map | Insights pill tab -> `/gaps` | Intact | Pending Stage 4 |
| `/numeric` | Numeric consistency check | Evidence / All pages -> `/numeric` | Intact | Pending Stage 4 |
| `/reproducibility` | Reproducibility X-ray | Evidence / All pages -> `/reproducibility` | Intact | Pending Stage 4 |
| `/overclaim` | Overclaim meter | Evidence / All pages -> `/overclaim` | Intact | Pending Stage 4 |
| `/audit` | Citation audit | Evidence / All pages -> `/audit` | Intact | Pending Stage 4 |
| `/prediction` | Prediction gate | Insights / All pages -> `/prediction` | Intact | Pending Stage 4 |
| `/decisions` | Decision log + conflict alerts | Dashboard Bell / All pages -> `/decisions` | Intact | Pending Stage 4 |
| `/provenance` | Provenance document + AI marks + CSV/JSON | All pages -> `/provenance` | Intact | Pending Stage 4 |
| `/settings` | Ollama/Gemini, 3 privacy opt-ins, key, ledger, **`uiMode` toggle**, reduce motion/transparency | Header Settings icon -> `/settings` | Intact | Pending Stage 1/4 |
| `/diagnostics` | Health, flags, extras, sample project onboarding | All pages -> `/diagnostics` | Intact | Pending Stage 4 |

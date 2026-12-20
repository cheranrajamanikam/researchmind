# UI Parity Matrix (Legacy -> New Glass Canvas UI)

Status: Skeleton created in **Phase 0**. Every row must map to a passing verification test before cutover (Rule 16).

| Legacy Route / Page | Key Actions & Shortcuts | New UI Location | Flag-Off (Legacy) | Parity Test |
|---|---|---|---|---|
| `/` (Overview) | Metrics, recent papers, active jobs, alerts | Dock -> History / Classic link + Workflow Canvas landing | Intact | Pending Phase 2/4 |
| `/workflow` | 8 checkpoints, rationale, approve gates | Canvas core graph (`WorkflowCanvas` + `GateNode`) | Intact | Pending Phase 2/4 |
| `/brief` | Multi-domain wizard, sublevels, skip, AI suggest, CP1 | `BriefNode` + slide-over/full `/brief` | Intact | Pending Phase 2/4 |
| `/topics` | Generate, cold start, pin/edit/merge/reject, matrix, CP2 | `TopicNode` + slide-over/full `/topics` | Intact | Pending Phase 2/4 |
| `/survey` | Search plan (CP3), screening/PRISMA (CP4), acquire (CP5), cards (CP6), outline (CP7), draft accept/edit/reject (CP8) | `CriteriaNode` + `StageNode` + `DraftPreviewNode` + `GateNode` + `/survey` | Intact | Pending Phase 2/4 |
| `/graph` | Citation/concept layers, clusters, rename, exports | Slide-over / full `/graph` (+ optional lazy 3D view toggle) | Intact | Pending Phase 3/4 |
| `/manuscript` | Accepted-only import, ledger, disclosures, MD/LaTeX/BibTeX/DOCX | `DraftPreviewNode` export toolbar + `/manuscript` | Intact | Pending Phase 2/4 |
| `/papers` | Library list/grid, filter, bulk, delete, reindex | Dock -> Library + `/papers` | Intact | Pending Phase 2/4 |
| `/papers/:id` | PDF viewer, page jump, verbatim quote highlight | Slide-over / full `/papers/:id` | Intact | Pending Phase 2/4 |
| `/upload` | Drag-drop PDF upload, rejection reasons, queue | Dock -> Library / TopBar Queue + `/upload` | Intact | Pending Phase 2/4 |
| `/search` | `Ctrl+K` hybrid/keyword search, jump to viewer | `Ctrl+K` + Dock -> Library/Evidence + `/search` | Intact | Pending Phase 2/4 |
| `/projects`, `/projects/:id` | Create/edit/delete project, `local_only` toggle | Top-center ProjectTab + `/projects` | Intact | Pending Phase 2/4 |
| `/threads`, `/threads/:id` | Saved Q&A threads, citations, reading mode | Dock -> Threads + `/threads` | Intact | Pending Phase 2/4 |
| Copilot drawer | Ask question, reading mode, provider/model badge | Bottom-center `CopilotDock` | Intact | Pending Phase 2/4 |
| Evidence drawer | Verbatim quotes, jump to page | Dock -> Evidence + RightToolbar eye toggle | Intact | Pending Phase 2/4 |
| `/evaluation` | Load samples, run eval, report export | Node/Classic menu + `/evaluation` | Intact | Pending Phase 2/4 |
| `/extraction` | Two-pass agreement review (confirm/edit/reject) | `StageNode` (Extract) + `/extraction` | Intact | Pending Phase 2/4 |
| `/diff` | Side-by-side paper comparison | Node/Classic menu + `/diff` | Intact | Pending Phase 2/4 |
| `/contradictions` | Tolerance slider, candidate conflicts | Node/Classic menu + `/contradictions` | Intact | Pending Phase 2/4 |
| `/references` | Find references, edit queries, save to reading list | Node/Classic menu + `/references` | Intact | Pending Phase 2/4 |
| `/reading` | Reading list status/notes | Node/Classic menu + `/reading` | Intact | Pending Phase 2/4 |
| `/receipts`, `/receipts/:id` | Search receipts inspection | Node/Classic menu + `/receipts` | Intact | Pending Phase 2/4 |
| `/prior-work` | Prior-work audit | `TopicNode` menu + `/prior-work` | Intact | Pending Phase 2/4 |
| `/gaps` | Candidate gap map | `TopicNode` menu + `/gaps` | Intact | Pending Phase 2/4 |
| `/numeric` | Numeric consistency check | Node/Classic menu + `/numeric` | Intact | Pending Phase 2/4 |
| `/reproducibility` | Reproducibility X-ray | Node/Classic menu + `/reproducibility` | Intact | Pending Phase 2/4 |
| `/overclaim` | Overclaim meter | `DraftPreviewNode` menu + `/overclaim` | Intact | Pending Phase 2/4 |
| `/audit` | Citation audit | `DraftPreviewNode` menu + `/audit` | Intact | Pending Phase 2/4 |
| `/prediction` | Prediction gate | Node/Classic menu + `/prediction` | Intact | Pending Phase 2/4 |
| `/decisions` | Decision log + conflict alerts | `GateNode` popover + TopBar Workflow + `/decisions` | Intact | Pending Phase 2/4 |
| `/provenance` | Provenance document + AI marks + CSV/JSON | Node/Classic menu + `/provenance` | Intact | Pending Phase 2/4 |
| `/settings` | Ollama/Gemini, 3 privacy opt-ins, key, ledger, **UI mode toggle (`RM_NEW_UI`)**, reduce motion/transparency | Dock -> Settings + `/settings` | Intact | Pending Phase 1/4 |
| `/diagnostics` | Health, flags, extras, sample project onboarding | TopBar Help + `/diagnostics` | Intact | Pending Phase 2/4 |

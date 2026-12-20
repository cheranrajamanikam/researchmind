# ResearchMind Glass Canvas UI Redesign — Progress

Branch: `feat/glass-canvas-ui` (from `feat/research-paper-workflow`)

| Stage | Status | Evidence | Next Step |
|---|---|---|---|
| Stage 0 — Baseline & Playwright oracle | `done` | `frontend/e2e/legacy-baseline.spec.ts` `1 passed (37.6s)`; 30 baseline screenshots captured in `docs/ui/baseline/screenshots/`; `docs/ui/baseline/` populated; `npm run build` main JS `142.50 kB` gzip; `python run.py --test` `85` backend + `24` frontend passed; `npm audit` noted 4 pre-existing/dev advisories | Install Stage 1 exact pinned dependencies & build `theme/` + `shell/` |
| Stage 1 — Foundation (tokens, fonts, glass, `uiMode`, shell chrome) | `in_progress` | Installing `lucide-react@1.94.0`, `zustand@5.1.0`, `motion@15.0.3`, `@fontsource-variable/fraunces@5.3.2`, `@fontsource-variable/manrope@5.3.2`, `@fontsource-variable/jetbrains-mono@5.3.1` | Build isolated `.rm-ui2` tokens, glass CSS, lazy `CanvasShell` + `Settings` toggle |
| Stage 2 — React Flow canvas & gates | `pending` | — | Install `@xyflow/react@13.1.0`, build `canvas/` & `docs/ui/parity.md` |
| Stage 3 — Motion & optional lazy 3D | `pending` | — | Pointer tilt, live edge pulses, gate unlock, optional lazy `three` |
| Stage 4 — Polish, A11y, Perf, Faults, Soak & Cutover | `pending` | — | axe-core, visual regression, FPS/bundle budgets, fault/soak tests, cutover |

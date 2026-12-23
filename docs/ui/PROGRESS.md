# Lumineer UI Redesign — Progress

Branch: `feat/lumineer-ui` (branched from Stage 0 baseline `8eb95e4`)

| Stage | Status | Evidence | Next Step |
|---|---|---|---|
| Stage 0 — Baseline & Plan | `done` | `8eb95e4` + `757d3a1`: 30 baseline screenshots, `openapi.json`, `frontend-api-calls.txt`, `lockfile-hashes.txt`, `pip-freeze.txt`, `npm-ls.txt`, `legacy-baseline.spec.ts` passing (`85` backend + `24` frontend, main JS `142.50 kB` gzip) | — |
| Stage 1 — Rename & Foundation | `done` | `1c6eb94`, `e260157`, `7e0cd72`, `269ed09`, `494f158`, `f1be0ee`, `9337848`: pinned deps (single deduped `react@19.3.0`), `brand.ts` + 18 renamed UI strings, `uiMode` + motion/transparency prefs, `.lm` tokens/glass/latin-only 3-font editorial stack (`Newsreader`, `Plus Jakarta Sans`, `IBM Plex Mono`), logo & shared components; `palette-and-brand.test.ts` 5/5 passed across all built JS/CSS chunks | — |
| Stage 2 — Editorial Landing Page | `done` | `0affa9e`, `ae24f00`, `df709a2`, `2d0a83e`: lazy R3F lumen hero + `Graph3D`, 10-section scroll landing page with WebGL-off fallback & responsive mobile nav; `landing.test.tsx` passed | — |
| Stage 3 — Bento Dashboard & App Shell | `done` | `0199d18`, `4756731`, `62ccfd8`, `c92c4b5`, `5b99c20`, `9d37b39`: `LumineerShell` (`Ctrl+K`, `aria-live`), aligned pill nav & AA contrast, Cognify-layout bento `Dashboard` wired to real APIs, `tabular-nums`, inner-route serif reading; Vitest 6/6 files (31/31 tests) passed, main JS `124.54 kB` gzip | — |
| Stage 4 — Proof, Cutover & GitHub Delivery | `done` | `02ca42d`, `d790a39`, `07b3164`, `afa97f5`, `2a69b0e`, `f616fcc`: `e2e/legacy-baseline.spec.ts` (1 passed) + `e2e/lumineer.spec.ts` (2 passed, 0 serious/critical axe-core violations light & dark, 12 screenshots in `docs/ui/screenshots/`, LCP `1152 ms`, CLS `0.001`, TTI `1034 ms`) | Push `feat/lumineer-editorial-typography` & open PR |

# Lumineer Performance & Bundle Measurements

All numbers below were measured directly on this machine (`Windows`, `Node v24.9.0`, `Python 3.11.9`, headless Chromium `chromium-1255` via Playwright) against the real built `frontend/dist` and isolated FastAPI + SQLite backend (`frontend/e2e/start-server.py`).

## Bundle Sizes (Gzip)

| Artifact | Stage 0 Baseline | Lumineer Build | Delta | Budget |
|---|---:|---:|---:|---|
| Main entry JS (`dist/assets/index-*.js`) | `142.50 kB` (`498.67 kB` raw) | `124.54 kB` (`444.68 kB` raw) | `-17.96 kB` | `<= +5 kB` (PASS) |
| Legacy CSS (`dist/assets/index-*.css`) | `14.44 kB` (`76.40 kB` raw) | `14.97 kB` (`79.34 kB` raw) | `+0.53 kB` | Scoped only |
| Lumineer CSS (`dist/assets/LumineerRoot-*.css`, lazy) | — | `3.87 kB` (`14.54 kB` raw) | lazy | Loaded only in Lumineer mode |
| `LumineerRoot` JS (lazy) | — | `2.40 kB` (`7.46 kB` raw) | lazy | Loaded only in Lumineer mode |
| `LumineerShell` JS (lazy) | — | `3.67 kB` (`10.48 kB` raw) | lazy | Loaded only in Lumineer mode |
| `Dashboard` JS (lazy) | — | `5.64 kB` (`17.56 kB` raw) | lazy | Loaded only in Lumineer mode |
| `LandingPage` JS (lazy) | — | `32.72 kB` (`93.90 kB` raw) | lazy | Loaded only unauthenticated / `/landing` |
| `lenis` JS (lazy) | — | `6.92 kB` (`24.48 kB` raw) | lazy | Loaded only when `!reduceMotion` |
| `Graph3D` + `HeroLumenScene` (lazy) | — | `7.10 kB` + `1.22 kB` | lazy | Loaded only when WebGL enabled |
| `react-three-fiber` / `three` chunk (lazy) | — | `245.79 kB` (`930.11 kB` raw) | lazy | **Not requested** in legacy mode or with WebGL disabled (verified by Playwright) |

## Runtime Measurements (`frontend/e2e/lumineer.spec.ts`)

| Metric | Measured | Target | Status |
|---|---:|---:|---|
| Landing Largest Contentful Paint (`LCP`, `1440x900` light) | `1152 ms` | `< 2500 ms` | PASS |
| Landing Cumulative Layout Shift (`CLS`, `1440x900` light) | `0.001` | `< 0.1` | PASS |
| Dashboard First Interactive (`Research overview` visible) | `1034 ms` | `< 2000 ms` | PASS |
| Landing scroll FPS (pinned/scroll choreography) | *unverified* | `60 fps` | Headless software GPU; real-GPU FPS not measured |
| 3D Graph pan FPS | *unverified* | `60 fps` | Headless software GPU; real-GPU FPS not measured |

## Notes
- Raw WebGL/GPU frame-rate benchmarks (`60 fps` target) and Safari `backdrop-filter` rendering require physical hardware/browsers outside this sandbox and are honestly recorded as `unverified`.
- Local latin-only editorial fonts (`@fontsource-variable/newsreader@5.3.1`, `@fontsource-variable/plus-jakarta-sans@5.3.1`, `@fontsource/ibm-plex-mono@5.3.2`) are bundled lazily in Lumineer mode; zero external CDN or font requests are made.

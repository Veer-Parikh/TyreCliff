# ADR 0008 · Static Next.js frontend

- Date: 2026-12-15
- Status: Accepted. Supersedes the presentation layer of [ADR 0007](0007-streamlit-frontend.md); the Streamlit app stays in the repository until its removal is confirmed.

The Streamlit app of ADR 0007 delivered the evaluation but not the narrative or interactive ceiling the project wanted: page silos, dashboard styling and a full-script rerun model. The frontend goal is a guided story with real charts and hands-on strategy exploration, hosted without operating a backend.

Build a static Next.js 16 app in `web/` over a versioned export bundle. `python -m tyrecliff frontend-export` distills the dataset and comparison artifacts into compact columnar JSON under `web/public/data` (~28 MB: meta, metrics/cliffs/curves/gradients, per-race laps and windows, per-race predictions, frozen cases) and commits with the app, so the site is self-contained for static hosting. Python remains the single source of truth; regenerating the bundle is a documented pipeline step.

The one-stop simulator and the baseline forecasters are ported to TypeScript (`web/lib/simulator.ts`). Parity fixtures are generated from the Python code and checked with `node --test` at 1e-9 tolerance, mirroring the repository's parity-test culture. Charts use ECharts behind a thin React wrapper with a shared dark theme; data loading is typed in `web/lib/data.ts` with session caching. Five pages: the story (narrative with embedded interactives), race explorer, results dashboard, strategy lab (live replay with adjustable assumptions and the ADR 0005 forecaster switch) and prediction browser.

Consequences:

- No live neural inference: weights are still not persisted, so "trying the model" means the precomputed paired predictions and the instant client-side replays. Persisting checkpoints would be a separate decision.
- The export bundle is a data contract: `schema_version` lives in `meta.json`, the export stage is covered by integration tests, and pages fail loudly when files are missing.
- Python checks are unchanged; the web app builds and tests with `npm run build` and `npm test` (Node ≥ 22.6 type stripping) until a CI job covers them.
- Deployment is static hosting only — no runtime network, no backend, read-only by construction.
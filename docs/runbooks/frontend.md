# Run the frontend

The frontend is a static Next.js app in `web/` over a versioned export bundle ([ADR 0008](../decisions/0008-static-nextjs-frontend.md)). Python stays the source of truth: `frontend-export` distills the dataset and comparison artifacts into compact JSON under `web/public/data`, and the app serves it with no backend and no runtime network.

## Prerequisites

Run the pipeline first — `collect`, `prepare`, `baseline`, `recurrent` and `compare` must have produced the dataset and comparison artifacts (see the [collection](collect-races.md) and [preparation](prepare-and-baseline.md) runbooks).

## Develop

```powershell
.\.venv\Scripts\python.exe -m tyrecliff frontend-export   # regenerate web/public/data
cd web
npm install
npm run dev                                                # http://localhost:3000
```

Pages: **Story** (`/`, the narrative with embedded interactives), **Race explorer** (`/explorer`), **Results** (`/results`), **Strategy lab** (`/playground`, live one-stop replay with the ADR 0005 forecaster switch and the frozen 2025 cases), **Prediction browser** (`/predictions`).

## Build and test

```powershell
cd web
npm run build   # production build; all routes prerender static
npm test        # simulator parity vs Python-generated fixtures (Node >= 22.6)
```

The parity fixtures in `web/tests/fixtures/` are generated from the Python simulator; regenerate them when `src/tyrecliff/strategy/simulator.py` or the baselines change, and keep `npm test` green.

## Data regeneration

Re-run `frontend-export` after any pipeline change; the bundle is committed so static hosting is self-contained. The export is covered by `tests/integration/test_export.py` and carries `schema_version` in `meta.json`.

## Superseded

The Streamlit app of [ADR 0007](../decisions/0007-streamlit-frontend.md) remains in the repository (`src/tyrecliff/frontend`, extra `[frontend]`, port 8501) pending removal confirmation. It reads the same artifacts directly and needs no export bundle.
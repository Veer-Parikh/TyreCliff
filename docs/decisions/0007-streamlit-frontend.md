# ADR 0007 · Streamlit frontend over artifacts

- Date: 2026-12-15
- Status: Accepted. The presentation layer was superseded by [ADR 0008](0008-static-nextjs-frontend.md); the app remains in the repository pending removal confirmation.

The project needed a presentation layer that shows the completed evaluation, lets a visitor explore real races and try the models, without duplicating pipeline logic or requiring model checkpoints the training pipelines never persist.

Build a Streamlit app (`src/tyrecliff/frontend`, extra `[frontend]`: streamlit ≥1.50 and plotly) that reads the pipeline artifacts read-only and calls pure model and simulator code. Five pages: Overview; Race explorer (per-race ZIP snapshots processed by the preparation functions); Results dashboard; Strategy playground (live one-stop replay with adjustable fresh-tyre pace, degradation and pit loss, the ADR 0005 forecaster switch, and the frozen historical cases); Prediction browser over the precomputed comparison predictions.

Consequences:

- No live neural inference: weights are not persisted, so "trying the model" means browsing the precomputed paired predictions and running the instant baselines. Persisting checkpoints would be a separate decision.
- Large artifacts load once per session via `st.cache_resource`; the app never mutates them. Local-first: `data/` and `artifacts/` are gitignored, so any hosted deployment needs a data strategy first.
- Page logic stays in thin render functions; data preparation and figures live in pure functions in `charts.py`, unit-tested with synthetic fixtures. An AppTest smoke renders every page against the real artifacts and skips without the extra or the artifacts, keeping CI unchanged.
- Docker gains a `frontend` target and compose service mounting `data/` and `artifacts/` read-only on port 8501.
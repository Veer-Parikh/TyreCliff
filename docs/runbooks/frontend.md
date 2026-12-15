# Run the frontend

The Streamlit frontend is a presentation layer over the pipeline artifacts: it reads `data/processed/dataset.json`, `artifacts/comparison.json` and the collected race snapshots read-only, and calls pure model and simulator code. It never writes artifacts and never retrains.

## Prerequisites

Run the pipeline first — `collect`, `prepare`, `baseline`, `recurrent` and `compare` must have produced the dataset and comparison artifacts (see the [collection](collect-races.md) and [preparation](prepare-and-baseline.md) runbooks). Without them every page shows a missing-artifact notice.

## Local

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[frontend]"
.\.venv\Scripts\python.exe -m streamlit run src/tyrecliff/frontend/app.py
```

Open the URL Streamlit prints (default <http://localhost:8501>). Pages:

- **Overview** — headline numbers and test-split accuracy.
- **Race explorer** — lap charts by compound with pit/caution marks, observed cliff cutoffs and track temperature, plus the prepared-window inspector.
- **Results dashboard** — accuracy tables, validation curves, ablations, cliff detection and input gradients from `artifacts/comparison.json`.
- **Strategy playground** — live one-stop replay: adjust fresh-tyre pace, degradation and pit loss, switch the ADR 0005 forecaster, or load the frozen historical cases.
- **Prediction browser** — every model's precomputed forecast on any scored window.

Live neural inference is intentionally absent: the training pipelines do not persist weights, so "trying the model" means the precomputed paired predictions and the instant baselines.

## Docker

```powershell
docker compose --profile frontend up --build frontend
```

The service mounts `data/` and `artifacts/` read-only and serves on port 8501.

## Tests

Frontend tests skip without the `[frontend]` extra. With it installed they also render every page headlessly against the real artifacts (AppTest), so run the suite after changing pages.
# 2026-12-14 · Recurrent forecasters and collection pilot

FastF1 3.10.0 attempted the 2024 Bahrain race and exited with one failure and zero snapshots. The importer saved `data/raw/manifest-2024-round-01.json`. Direct timing requests for Bahrain and Abu Dhabi returned HTTP 401 from Formula 1 without authentication and HTTP 404 from the FastF1 mirror. Full backfill is pending authenticated access or a complete set of cached snapshots.

The scratch RNN and LSTM use a single normalized lap-time residual per timestep and a shared linear readout across forecast horizons. The loss masks missing future laps and fits the scaling statistics on training windows. The fixture integration test changed held-out labels and verified identical forecasts. The artifact contains the per-epoch train and validation RMSE and the prediction rows from the final epoch.

| Check | Observed result |
| --- | --- |
| `python -m tyrecliff smoke` | Passed |
| `python -m ruff check .` | Passed |
| `python -m ruff format --check .` | Failed on existing formatting in baseline, ingestion and preparation. Changed Python files pass. |
| `python -m pytest -q` | 15 passed, including both finite-difference checks and the float64 PyTorch parity test |

Real baseline metrics, recurrent curves, and Phase 5 comparisons are pending the complete dataset.

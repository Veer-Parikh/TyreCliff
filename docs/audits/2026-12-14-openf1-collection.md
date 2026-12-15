# 2026-12-14 · OpenF1 adapter and complete collection

Formula 1 moved live timing behind F1TV account authentication in October 2026. The FastF1 Bahrain pilot had failed with HTTP 401 and an empty mirror. This session replaced the acquisition source with the free OpenF1 API (ADR 0006), verified field availability against the data contract and completed the full collection.

The OpenF1 adapter implements the existing RaceSource protocol and synthesizes FastF1-shaped laps.csv plus optional weather and race-control tables from OpenF1's stints, laps, weather and race-control endpoints. The dataset range moved to 2023–2025: 70 races (22, 24, 24). Pit in/out derives from stint boundaries because OpenF1 does not serve the pit endpoint for 2023. Per-lap track status derives from a state machine over race-control messages: safety-car and flag transitions, non-green when a caution was set during a lap window or the state at its end is non-green. The cancelled 2023 Emilia Romagna Grand Prix is excluded through the API cancellation flag.

Live collection exposed three source-data behaviors, each covered by a test: the 404 pit endpoint for 2023 sessions; lap records without a session timestamp (2023 Australia lap 1), retained with empty fields and unknown status; and phantom one-lap stints beyond the final lap (Spa 2024 and two edge stints), dropped so they create no pit boundary, with a gap beyond three laps failing the race as a suspected truncated response. OpenF1 sheds sustained load with HTTP 429; the adapter paces at one request per second and retries with backoff.

The backfill completed with 70 snapshots and zero failures: 24,479 (2023), 26,629 (2024) and 26,265 (2025) lap rows, 77,373 total. The preparation chain ran on real snapshots: 2023 Bahrain produced 729 windows with balanced pit exclusions and 100% track-temperature coverage.

Known fidelity gap: the OpenF1 race-control feed for Spa 2024 omits the red-flag suspension (23 messages, no RED flag). The session's lap and weather timelines remain continuous, and the only visible artifact is one caution-period lap marked green out of 77,373.

| Check | Observed result |
| --- | --- |
| `python -m ruff check .` | Passed |
| `python -m ruff format --check` on changed files | Passed |
| `python -m pytest -q` | 32 passed, including 10 new OpenF1 tests |
| `collect --from-season 2023 --to-season 2025` | 70 snapshots, 0 failures |
| Manifest coverage | 22/22, 24/24, 24/24 snapshots |

## Real-data scoring

Preparation produced 50,293 windows (15,164 train, 17,730 validation, 17,399 test) with 1,241 observed cliff events across splits. The baseline, recurrent and comparison stages scored 272,202, 181,468 and 725,872 paired predictions; comparison plots rendered to `artifacts/comparison-plots/`. Weighted MAE/RMSE in seconds:

| Model | Validation MAE | Validation RMSE | Test MAE | Test RMSE |
| --- | --- | --- | --- | --- |
| last_value | 0.529 | 1.491 | 0.441 | 1.068 |
| linear_trend | 1.167 | 4.157 | 1.360 | 5.077 |
| gradient_boosting | 0.799 | 1.549 | 0.757 | 1.494 |
| scratch_rnn | 0.823 | 1.551 | 0.735 | 1.398 |
| scratch_lstm | 1.107 | 2.061 | 1.036 | 1.837 |
| torch_gru | 0.594 | 1.164 | 0.483 | 1.089 |
| torch_lstm | 0.580 | 1.119 | 0.498 | 1.141 |
| temporal_transformer | 0.587 | 1.187 | 0.553 | 1.327 |

Last-value leads on MAE in both splits. torch_lstm has the best validation RMSE; last-value has the best test RMSE (1.068 vs 1.089 for torch_gru). Linear trend degrades worst and produces the most cliff false alarms (624 vs 340 for last-value on validation HARD), because extrapolated degradation crosses the cliff threshold on stable stints. Phase 6 historical cases and report conclusions remain.
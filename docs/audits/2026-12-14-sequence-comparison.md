# 2026-12-14 · Sequence comparison

The three-season fixture exercised collection, preparation and forecasts from all eight real estimators. The comparison emitted 96 paired predictions across validation and test, checked exact held-out coverage, reported exact stint-length and censoring counts, and rejected an artifact with a missing baseline prediction. It also emitted validation curves for two ablations of each PyTorch model and three input gradient profiles.

The initial PyTorch configuration uses one residual input per lap, width 16, a fixed epoch budget and training-only normalization. History-length and hidden-width variants are evaluated on validation windows using the same seed and minibatch order. Input gradients summarize the absolute derivative of the next-lap estimate over windows from the longest available validation stints.

| Check | Observed result |
| --- | --- |
| `python -m tyrecliff smoke` and `python -m tyrecliff compare --help` | Passed |
| `python -m ruff check .` | Passed |
| `python -m ruff format --check .` | Existing format failures in baseline, ingestion and preparation. Changed Python files pass. |
| `python -m pytest -q` | 16 passed with PyTorch and scikit-learn installed |

Real scores depend on the full race manifest. Weather and fuel-proxy ablations still need cutoff-safe feature inputs. Plotting and validation-based stint buckets remain pending.

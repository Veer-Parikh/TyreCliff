# 2026-12-14 · Sequence covariates and plots

The three-season fixture exercised the weather join through raw snapshot preparation, all four ablations for each PyTorch model, and the eight-model paired comparison. Fixture observations at the lap end were included. Later records, unsorted input and a nonfinite reading did not contaminate earlier lap features. Temperature normalization used only observed training values. The leakage test verified neutral imputation with a separate missingness channel, and verified that fuel still runs when legacy windows lack training weather.

The plot CLI wrote two PNGs from a saved artifact without retraining. The validation figure includes the residual-history reference and all four ablation series. The input gradient figure shows the cutoff and preceding laps for the longest validation stints. Fixture plots are workflow previews.

| Check | Observed result |
| --- | --- |
| `python -m tyrecliff smoke` | Passed |
| `python -m ruff check .` | Passed |
| `python -m ruff format --check .` | Existing formatting failures in baseline and ingestion. Changed files pass. |
| `python -m pytest -q` | 18 passed |

Authenticated race collection is still required for real-data ablation results and final plots. [Feature decision](../decisions/0004-sequence-covariates.md)

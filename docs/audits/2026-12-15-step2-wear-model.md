# Audit · Step 2: tyre wear decomposition with uncertainty

- Date: 2026-12-15 · Phase: review plan step 2, [phase 7](../plans/phases/phase-7-wear-and-report-card.md)
- Scope: build the tyre model the review asked for — fuel, tyre age and compound separated,
  with uncertainty, trained on 2023–24 — and test the done-criterion: beat the copied-lap
  baseline over 5–15 lap horizons. Design recorded in [ADR 0009](../decisions/0009-wear-decomposition.md).
- Commands and observed results:
  - `.venv/Scripts/python.exe -m tyrecliff wear --output artifacts/wear.json`
    (15 horizons, 40 race-level bootstrap replicates, seed 42).
  - `.venv/Scripts/python.exe -m pytest tests/unit/test_wear.py tests/integration/test_wear_pipeline.py -q`

## Method

Prepared windows carry one-to-three-lap targets, so long horizons are scored against the lap
table: a window qualifies at horizon h when the lap at cutoff+h is eligible and on the same
stint. Fit uses the train and validation seasons (2023–24, the review's instruction), so
validation metrics are training diagnostics and 2025 is the only held-out evaluation.

The model centers every driver–race group, which absorbs the pace level and identifies the
shape around it: linear fuel burn over race laps plus a piecewise-linear wear curve per
compound over tyre age (knots 4, 8, 12, 16, 20, 25, 30, 40). A two-stage least-squares fit
drops residuals beyond four robust sigmas (caution restarts and mistakes would otherwise
dominate: the unfiltered fit reported sigma 6.6 s) and refits. A recency weight blends the
history level with its recent deviation on a fixed grid chosen on the train split. A forecast
is level + recency deviation + structural delta from the cutoff (wear-curve change plus fuel
burn), so with a flat curve and recency one it reduces to copying recent pace.

Uncertainty: 40 bootstrap replicates resample races with replacement and refit the curves;
the predictive spread combines replicate variance with the training residual sigma, and 80/95
coverage is reported on the test split. Trained weights, sigma and the recency weight are
persisted in the artifact.

## Results

| Horizon | Test n | Wear MAE | Last-value MAE | Wear RMSE | Last-value RMSE |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 16,181 | 0.455 | 0.377 | 1.289 | 0.981 |
| 3 | 14,207 | 0.611 | 0.551 | 1.774 | 1.558 |
| 5 | 12,308 | 0.723 | 0.688 | 2.550 | 2.443 |
| 7 | 10,703 | 0.847 | 0.815 | 2.999 | 2.891 |
| 10 | 8,369 | 0.951 | 0.951 | 3.225 | 3.177 |
| 12 | 6,960 | 1.020 | 1.033 | 3.423 | 3.362 |
| 15 | 5,199 | 1.165 | 1.180 | 3.817 | 3.743 |

Mean over horizons 5–15 on test: **MAE 0.951 s (wear) vs 0.946 s (last value)** — wear wins
6 of 11 horizons; **RMSE 3.240 vs 3.164**, wear wins 0 of 11. Validation (training
diagnostic): 0.831 vs 0.823. Coverage on 152,535 test window-horizon pairs: 96.7% inside
the 80% band, 98.4% inside the 95% band. Fitted structure: fuel −0.048 s/lap, residual
sigma 1.758 s, recency weight 1.0.

Curve values in seconds (group-centered), ages 1/5/10/15/20/25/30/40:

| Compound | 1 | 5 | 10 | 15 | 20 | 25 | 30 | 40 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| HARD | −0.84 | −3.23 | −2.80 | −2.65 | −2.48 | −2.29 | −2.32 | −2.22 |
| MEDIUM | −0.83 | −3.19 | −2.73 | −2.52 | −2.43 | −2.32 | −2.38 | −2.37 |
| SOFT | −0.78 | −3.00 | −2.68 | −2.44 | −2.24 | −2.35 | −2.30 | −2.81 |
| INTERMEDIATE | +3.04 | +10.83 | +6.54 | +6.07 | +5.57 | +6.06 | +5.83 | +4.64 |

## Reading the numbers

- **The done-criterion is not met.** At 5–15 laps the wear model ties last value on MAE
  (0.951 vs 0.946) and loses on RMSE at every horizon. With the recency weight pinned at
  1.0 the forecast reduces to "recent pace plus a pooled structural delta", and that delta
  (~0.05 s/lap) is too small against per-window level noise to produce a win. The negative
  result is the measurement; the model is not tuned until it passes.
- **The pooled curve is confounded.** The V-shape (slow at age 1, fast at ages 2–5) mixes
  tyre warm-up and out-lap traffic with actual wear, and the INTERMEDIATE offset absorbs
  wet-race conditions the driver-race centering cannot separate. Clean identification needs
  within-stint position control or second-stint-only fits; phase 7 carries that.
- **The intervals are conservative.** The residual distribution is heavy-tailed (caution
  laps, mistakes), so the 80% band contains 96.7% of test errors. Useful as a safety bound,
  not yet as a calibrated risk.
- What the step does deliver: interpretable per-compound curves, persisted weights and
  sigma, bootstrap intervals, and a measured answer to the review's hypothesis on this data.
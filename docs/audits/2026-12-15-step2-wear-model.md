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

The final design is an additive decomposition with two-way fixed effects. Lap times are
centered within each (race, lap) cell across drivers and within each driver–race by
alternating projections: the cell effect removes fuel burn-off, track evolution and weather,
the driver–race effect removes pace level, which predictions take from the observed history
anyway. What remains identified is tyre-specific: a per-compound intercept and
piecewise-linear wear curve over tyre age (knots 4–40), plus warm-up penalties on the first
two laps of a stint. Dirty-air flags (gap to the car ahead under 2 s / under 1 s, from
OpenF1 interval data) enter as nuisance columns; they are excluded from prediction because
traffic at a horizon is not forecastable and the history level absorbs the current state.

Fuel progression re-enters prediction through a slope estimated from cell-effect series
(field-mean lap time per race lap, regression on lap number within races): the variation is
common to every driver, so it cannot confound with tyre age, and applying it to a deterministic
lap delta leaks nothing. A recency weight blends the history level with its recent deviation on
a grid chosen on the train split. Uncertainty: 40 bootstrap replicates resample races with
replacement and refit the curves; the predictive spread combines replicate variance with the
training residual sigma; 80/95 coverage is reported on test. Weights, intercepts, warm-up
penalties, traffic coefficients, the fuel slope, sigma and the recency weight are persisted.

## Results (final design)

Test split, 2025, eligible windows per horizon:

| Horizon | n | Wear MAE | Last-value MAE | Wear RMSE | Last-value RMSE |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 16,181 | 0.456 | 0.377 | 1.309 | 0.981 |
| 3 | 14,207 | 0.612 | 0.551 | 1.797 | 1.558 |
| 5 | 12,308 | 0.722 | 0.688 | 2.551 | 2.443 |
| 7 | 10,703 | 0.844 | 0.815 | 3.000 | 2.891 |
| 10 | 8,369 | 0.950 | 0.951 | 3.231 | 3.177 |
| 15 | 5,199 | 1.171 | 1.180 | 3.829 | 3.743 |

Mean over horizons 5–15: **MAE 0.952 s (wear) vs 0.946 s (last value)** — wear wins 7 of 11
individual horizons; **RMSE 3.245 vs 3.164**, wear wins 0 of 11. Validation (training
diagnostic): 0.818 vs 0.823. Coverage on 152,535 test window-horizon pairs: 73.9% inside the
80% band, 86.1% inside the 95% band. Fitted structure: fuel slope −0.061 s/lap, dirty-air
+0.134 s / very-close +0.188 s, warm-up penalties ≈ 0, residual sigma 0.563 s, recency 1.0.

Wear curves in seconds (group-centered), ages 1/2/5/10/15/20/25/30/40:

| Compound | 1 | 2 | 5 | 10 | 15 | 20 | 25 | 30 | 40 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| HARD | 0.06 | 0.11 | 0.30 | 0.62 | 0.90 | 1.15 | 1.37 | 1.41 | 1.62 |
| MEDIUM | 0.17 | 0.33 | 0.75 | 1.10 | 1.37 | 1.58 | 1.73 | 1.87 | 1.74 |
| SOFT | 0.04 | 0.08 | 0.22 | 0.53 | 0.96 | 1.10 | 1.24 | 1.33 | 1.76 |
| INTERMEDIATE | 0.13 | 0.27 | 0.36 | −0.24 | −0.21 | −0.36 | −0.44 | −0.41 | −0.89 |

Bootstrap sd of the curve at age 20: HARD 0.19, MEDIUM 0.24, SOFT 0.30, INTERMEDIATE 1.59.

## First iteration, superseded the same day

The first accepted design centered per driver–race only and fit fuel as a pooled coefficient.
It tied last value (h5–15 MAE 0.951 vs 0.946) but its curves were confounded: a V-shape at
young ages (slow at age 1, fast at 2–5) mixed warm-up and out-lap traffic with wear, and the
INTERMEDIATE curve absorbed a +10 s wet-race offset. Its detection-style reading — that the
pooled curve could not be trusted as a wear curve — is why the identification was rebuilt:
within a driver–race, fuel burn and tyre age are collinear inside every stint, so no pooled
coefficient separates them.

## Reading the numbers

- **The done-criterion is not met.** Mean h5–15 MAE is a tie (0.952 vs 0.946, with wear ahead
  on 7 of 11 individual horizons and on validation), and RMSE — tail behaviour — loses at every
  horizon. The model was not tuned until it passed.
- **The curves are now interpretable.** HARD/MEDIUM/SOFT rise monotonically with age at
  plausible slopes (~0.03–0.06 s/lap); warm-up penalties measure ≈ 0 once out-lap traffic is
  absorbed by the dirty-air flags. INTERMEDIATE remains unphysical (negative drift, bootstrap sd
  1.59): wet sessions mix compounds and conditions within stints, so its "curve" is a selection
  artefact and should not be quoted.
- **The intervals are slightly tight.** 73.9% coverage of a nominal 80% band: the robust
  4-sigma fit cut removed heavy tails from the training residuals (sigma 0.563), but test
  errors still contain caution-era laps the point model cannot see. The bands are usable as
  safety bounds, not yet as calibrated risk; tail-aware intervals are open work.
- **What step 2 delivers**: clean per-compound wear curves, persisted weights, traffic and fuel
  separated without confounding, and a measured answer to the review's hypothesis — on this
  data a copied lap is still as good as the tyre model at 5–15 laps, and better in the tails.

## Remaining verification

- Calibrated cliff probability and tail-aware intervals (phase 7).
- Multi-seed runs; delta-framed sequence retraining (phase 7).
- INTERMEDIATE identification under mixed conditions (phase 7).
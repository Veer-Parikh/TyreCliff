# ADR 0009 · Wear decomposition with bootstrap uncertainty

Accepted 2026-12-15 for step 2 of the external review plan.

Step 1 showed the forecast ranking was a target-framing artefact and that "cliff" labels mixed
tyre events with traffic. The review's step 2 asks for a tyre model instead of a pace forecaster:
fuel, tyre age and compound separated, with uncertainty, trained on 2023–24 and beating the
copied-lap baseline over 5–15 lap horizons.

Decision: an additive decomposition per driver-race. The driver-race pace level is absorbed by
centering, which identifies the shape around it: linear fuel burn over race laps, and a
piecewise-linear wear curve per compound over tyre age (knots at 4, 8, 12, 16, 20, 25, 30, 40).
Compounds with fewer than 500 training laps get no curve and their windows are excluded (WET,
47 laps, cannot carry one). A recency weight on the mean of the last three history residuals is
selected on the train split over a fixed grid, carrying recent state (traffic, mistakes) that the
wear curve cannot see. Uncertainty comes from 40 race-level bootstrap replicates refitting the
curves; the predictive spread combines replicate variance with the training residual sigma, and
80/95 coverage is reported on the test split.

Fit uses the train and validation seasons (2023–24) as the review instructs, so validation
metrics are training diagnostics and the 2025 test split is the only held-out evaluation.
Trained weights, sigma and the recency weight are persisted in the artifact, closing the
"weights are not saved" gap. Prepared windows only carry 1–3 lap targets, so horizons up to 15
are scored against the lap table: a window qualifies at horizon h when the lap at cutoff+h is
eligible and on the same stint.

Out of scope here: traffic and gap-to-car-ahead (step 3), per-lap temperature (not in the lap
contract), calibrated cliff probability and multi-stint strategy. Those remain phase 7 work.
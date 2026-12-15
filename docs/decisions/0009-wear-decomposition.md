# ADR 0009 · Wear decomposition with two-way fixed effects

Accepted 2026-12-15 for step 2 of the external review plan; revised the same day after
the identification audit found the first design confounded.

Step 1 showed the forecast ranking was a target-framing artefact and that "cliff" labels mixed
tyre events with traffic. The review's step 2 asks for a tyre model instead of a pace forecaster:
fuel, tyre age and compound separated, with uncertainty, trained on 2023–24 and beating the
copied-lap baseline over 5–15 lap horizons.

Decision: an additive decomposition with two-way fixed effects. Lap times are centered within
each (race, lap) cell across drivers and within each driver–race, by alternating projections —
the least-squares solution of the two-way FE model. The cell effect removes fuel burn-off, track
evolution and weather; the driver–race effect removes pace level, which predictions take from
the observed history anyway. What remains identified is tyre-specific: a per-compound intercept
and piecewise-linear wear curve over tyre age (knots 4, 8, 12, 16, 20, 25, 30, 40), plus explicit
warm-up penalties on the first two laps of a stint. Compounds with fewer than 500 training laps
get no curve and their windows are excluded (WET, 47 laps, cannot carry one).

The first accepted version centered per driver–race only and fit fuel as a coefficient. The
identification audit showed that design confounded: within a driver–race, fuel burn and tyre age
are collinear within every stint, and driver-subset composition biases the slope. Lap-level
centering removes fuel as a common effect instead of estimating it.

Dirty-air flags (gap to the car ahead under 2 s and under 1 s, from OpenF1 interval data joined
to laps by elapsed time) enter as nuisance columns so pack-running does not bias the curves. They
are excluded from prediction: traffic at a horizon is not forecastable, and the history level
absorbs the current state.

A recency weight blends the history level with its recent deviation on a fixed grid chosen on
the train split. Uncertainty: 40 bootstrap replicates resample races with replacement and refit
the curves; the predictive spread combines replicate variance with the training residual sigma,
and 80/95 coverage is reported on the test split. Trained weights, intercepts, warm-up penalties,
traffic coefficients, sigma and the recency weight are persisted in the artifact.

Fit uses the train and validation seasons (2023–24) as the review instructs, so validation
metrics are training diagnostics and the 2025 test split is the only held-out evaluation.
Prepared windows only carry 1–3 lap targets, so horizons up to 15 are scored against the lap
table: a window qualifies at horizon h when the lap at cutoff+h is eligible and on the same
stint.

The strategy simulator gained a `current_degradation_seconds_per_lap` scenario parameter for the
old-tyre carry-forward past the forecast horizon; the default 0.0 matches the measured worn-tyre
slope (fuel burn-off cancels tyre wear), so stop laps still rank earliest-first until a wear
curve supplies a steeper old-tyre branch.

Out of scope here: calibrated cliff probability, undercut responses in the replay, multi-seed
runs and delta-framed sequence retraining. Those remain phase 7 work.
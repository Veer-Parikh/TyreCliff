# ADR 0012 · Calibrated cliff probability

- Date: 2026-12-16 · Status: Accepted
- Phase: [phase 7 step 2](../plans/phases/phase-7-wear-and-report-card.md), closes the open
  "calibrated cliff probability" item carried from the 2026-12-15 review

## Context

Cliff risk was a threshold label: a two-lap 1.0 s slowdown above the history median, re-scored
on persistent events after the recovery audit. The review asked for a calibrated probability
("30% within five laps") with a reliability diagram instead.

## Decision

- Label per prepared window: 1 when a persistent cliff begins within the next five laps
  (onset by the existing two-lap rule, then no lap within five of the onset at or below the
  pre-cliff median + 0.5 s), 0 when no onset occurs inside the horizon, and excluded when the
  five-lap future is censored or the follow-up is empty. Labels come from the prepared dataset
  alone; no new collection.
- Features are cutoff-time only: history slope, last-lap deviation from the history median,
  tyre age, laps remaining, mean history track temperature, cutoff lap number, and compound
  one-hot. Standardised on train statistics.
- Model: logistic regression (scikit-learn, regularisation 1.0) fit on the train split.
  Calibration: isotonic regression fit on the validation split only; the test split is scored
  with both the raw and the calibrated probability and never influences any fit.
- Reported per split: n, positives, base rate, Brier, log loss, AUC, precision and recall at
  0.5, ten equal-width reliability bins, and the base-rate Brier for comparison. A reliability
  diagram renders with matplotlib when the plots extra is installed.
- Command: `tyrecliff cliff-probability --dataset … --output … [--plot …]`; artifacts are
  version-stamped with dataset and split ids like every other artifact.

## Consequences

- The machinery ships and is deterministic; tests cover labels, calibration math and the
  pipeline on a synthetic dataset.
- The measurement is a negative result and is published as such: AUC 0.563 → 0.570 on the
  2025 test split and 0.442 → 0.465 on the untouched 2026 exam; calibrated Brier equals the
  base-rate Brier on 2025 and is worse than it on 2026; reliability collapses onto the base
  rate with no window ever reaching 0.5. Window-level cliff risk is not learnable from
  pace-history features under the frozen protocol.
- Because the probability reduces to the base rate, downstream strategy use (cliff-aware pit
  windows) stays open until a label or feature set carries signal; inventing one now would be
  tuning against a metric the honest measurement says is empty.
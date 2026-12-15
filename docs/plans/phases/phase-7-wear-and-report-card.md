# Phase 7 · Wear curves, traffic, report card and the 2026 exam

Status: planned 2026-12-15 after the external review. Step 1 of the review plan is complete —
the corrected fresh-tyre gain, cliff label and model-target framing are re-derived in the
[correction audit](../../audits/2026-12-15-step1-corrections.md) and published in the
[results report](../../../reports/final-results.md). Steps 2–5 below are the review's plan for
what remains; work them in order.

## 2 · Tyre model with uncertainty

Separate fuel, tyre age, compound and traffic in one wear model instead of predicting pace as a
single residual stream. Train on 2023–24, validate on 2025 with multi-seed runs and saved
weights. Cliff risk becomes a calibrated probability ("30% within five laps") with a reliability
diagram, not a threshold label.

Done when: the model beats last value over 5–15 lap horizons (the review's bar), the sequence
models are retrained under the delta framing from `baseline --target-mode delta`, and calibration
is checked. Benchmark: arXiv 2512.00640v1 does tyre-wear curves on public data.

Status 2026-12-15: first iteration built and measured — pooled additive decomposition with
bootstrap intervals, trained on 2023–24, weights persisted ([audit](../../audits/2026-12-15-step2-wear-model.md),
[ADR 0009](../../decisions/0009-wear-decomposition.md)). It ties last value at 5–15 laps
(test MAE 0.951 vs 0.946, RMSE worse at every horizon): the bar is **not met**. Open work:
within-stint position control or second-stint-only identification for the wear curve,
per-window slope shrinkage, traffic covariates, calibrated cliff probability, multi-seed
runs and delta-framed sequence retraining.

## 3 · Strategy with gaps, traffic and undercuts

OpenF1 publishes gap-to-car-ahead; collect it. The simulator gains traffic awareness (dirty air
behind cars ahead), undercut responses from rivals, and a wear curve from phase 2 for the
old-tyre branch, so stop laps have a genuine interior optimum instead of "earliest stop wins
under flat old-tyre pace".

Done when: replays pick sensible stop windows, not the first feasible lap, and the break-even
sensitivity is computed against measured rather than assumed fresh-tyre gain.

## 4 · Pit-wall report card

Grade every real stop in 2023–25: time lost versus the best one-stop window, the model's
confidence at the decision lap, and whether the recorded call was optimal under measured
assumptions. This is the project's most distinctive output.

Done when: anyone can look up a race on the site and see the verdict; the report card becomes
the main page.

## 5 · The 2026 final exam

Freeze every pipeline, threshold and scenario rule from phases 1–7. Confirm OpenF1 covers the
2026 season, collect it once, run the frozen pipeline once, publish whatever the result is —
including a loss. The 2025 test split is no longer unseen (the 2026-12-15 review read it).

Done when: 2026 results are published with the frozen code and no post-hoc tuning.

## Small gaps to close along the way

- Persist trained weights (currently only metrics and predictions are artifacts).
- CI coverage for `web/` (build + parity tests), not just Python.
- A LICENSE file.
- Multiple seeds for ablations; the current tables are single-seed.
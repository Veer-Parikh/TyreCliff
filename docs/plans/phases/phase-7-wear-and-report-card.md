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

Status 2026-12-15: built, measured, and rebuilt once. The first iteration (pooled additive
decomposition, [audit](../../audits/2026-12-15-step2-wear-model.md),
[ADR 0009](../../decisions/0009-wear-decomposition.md)) tied last value at 5–15 laps but its
curves were confounded; the same-day identification rebuild — two-way fixed effects, warm-up
penalties, dirty-air nuisance columns from collected gap data, fuel slope from cell effects —
produces monotone, interpretable curves and the same tie (test MAE 0.952 vs 0.946, 7 of 11
horizons on MAE, 0 of 11 on RMSE). The bar is **not met** and was not tuned until met. Open
work: calibrated cliff probability, tail-aware intervals (coverage 73.9% of a nominal 80%
band), INTERMEDIATE identification under mixed conditions, multi-seed runs, delta-framed
sequence retraining.

## 3 · Strategy with gaps, traffic and undercuts

OpenF1 publishes gap-to-car-ahead; collect it. The simulator gains traffic awareness (dirty air
behind cars ahead), undercut responses from rivals, and a wear curve from phase 2 for the
old-tyre branch, so stop laps have a genuine interior optimum instead of "earliest stop wins
under flat old-tyre pace".

Step 3 status 2026-12-15: gap-to-car-ahead collected for all 70 races
(`backfill_gaps.py`, OpenF1 `/intervals` joined to laps on the elapsed-time timeline;
70,924 rows, 52.4% of laps within 2 s of the car ahead, 32.2% within 1 s). Dirty-air flags
enter the wear fit as nuisance columns (+0.134 s at <2 s, +0.188 s at <1 s). The strategy
simulator gained `current_degradation_seconds_per_lap` for the old-tyre carry-forward with
Python/TypeScript parity regenerated at 1e-9 and a Strategy-lab slider. Demo: at a 0.03 s/lap
old-tyre rate the Emilia case flips from mixed stay/pit to pitting, but every recommended stop
lap stays the earliest feasible one — with worn-net pace ≈ 0 and fresh-net pace positive, no
degradation rate produces an interior optimum. Stop windows therefore need undercut and track
position effects, which remain open here.

Done when: replays pick sensible stop windows, not the first feasible lap, and the break-even
sensitivity is computed against measured rather than assumed fresh-tyre gain.

## 4 · Pit-wall report card

Grade every real stop in 2023–25: time lost versus the best one-stop window, the model's
confidence at the decision lap, and whether the recorded call was optimal under measured
assumptions. This is the project's most distinctive output.

Done when: anyone can look up a race on the site and see the verdict; the report card becomes
the main page.

Step 4 status 2026-12-15: done. `tyrecliff report-card` grades 1,814 of 2,531 recorded stops
(717 ungraded: no usable wear curve, or too early for a decision window) under the measured
assumptions of [ADR 0010](../../decisions/0010-pit-wall-report-card.md); the sidecar exports with
`frontend-export` and the Pit wall page is the site home: race lookup, timing-style table sorted
worst-first, flag-coloured verdicts, assumptions on the page. Headline: optimal-call share 0.7%,
median time lost 5.7 s — the one-stop model rarely endorses the recorded calls, and the page says
the grade is conditional on ignoring undercuts, position and neutralizations.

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
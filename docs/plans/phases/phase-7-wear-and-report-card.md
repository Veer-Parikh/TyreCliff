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
horizons on MAE, 0 of 11 on RMSE). The bar is **not met** and
was not tuned until met. INTERMEDIATE identification under mixed conditions closed 2026-12-16
as unidentifiable and excluded from the decomposition (stratified wet/dry fits below,
[ADR 0015](../../decisions/0015-observed-gap-traffic-and-intermediate-scope.md)); condition-
stratified curves remain open, blocked on carrying TrackStatus into the prepared dataset.

Step 2 addendum 2026-12-16: calibrated cliff probability closed as a measured negative —
logistic fit with isotonic calibration on validation, AUC 0.570 on the 2025 test and 0.465 on
the untouched 2026, calibrated Brier equal to (2025) and worse than (2026) the base-rate
predictor, reliability collapsed onto the base rate. Protocol and numbers:
[ADR 0012](../../decisions/0012-calibrated-cliff-probability.md) and the
[audit](../../audits/2026-12-16-cliff-probability.md).

Step 2 addendum 2026-12-16 (second pass): delta-framed sequence retraining and multi-seed
headlines closed — under delta framing all sequence models beat last value with paired CIs
excluding zero on both splits ([ADR 0013](../../decisions/0013-delta-framing-and-seed-ensembles.md)).
Conformal wear intervals, multi-seed bagging and detection calibration closed in the same pass:
coverage 81.2% / 95.3% on the frozen test split against 73.9% / 86.1% for the bootstrap band,
seed spread ≤ 0.0024 s, and detection plateaued at F1 ≤ 0.19 under every detector tried
([ADR 0014](../../decisions/0014-conformal-wear-intervals-and-detection-calibration.md),
[audit](../../audits/2026-12-16-conformal-and-detection.md)).

## 3 · Strategy with gaps, traffic and undercuts

OpenF1 publishes gap-to-car-ahead; collect it. The simulator gains traffic awareness (dirty air
behind cars ahead), undercut responses from rivals, and a wear curve from phase 2 for the
old-tyre branch, so stop laps have a genuine interior optimum instead of "earliest stop wins
under flat old-tyre pace".

Step 3 status 2026-12-15: gap-to-car-ahead collected for all 70 races
(`backfill_gaps.py`, OpenF1 `/intervals` joined to laps on the elapsed-time timeline;
70,924 rows, 52.4% of laps within 2 s of the car ahead, 32.2% within 1 s). Dirty-air flags
enter the wear fit as nuisance columns (+0.134 s at <2 s, +0.188 s at <1 s). Second pass
(ADR 0011): the simulator charges per-lap traffic penalties from the collected gaps on both
branches; stop branches can carry a rejoin penalty (default off). Old-tyre carry-forward
degrades at the wear-curve slope at the decision tyre age in `replay_case` and the report
card. Parity fixtures cover traffic and rejoin at 1e-9. Report card reports best-stop windows
and break-even pit loss: 771 of 1,308 stop-recommended grades pick an interior stop (median
window 5 laps); median break-even 49.5 s where stopping is recommended. The three frozen cases
recommend stay-out (break-even 17.4 / −6.1 / 8.5 s vs the 20–26 s grid): their recorded calls
were positional.

Step 3 closure 2026-12-16: the ADR 0011 clean-air override (penalties zeroed for 3 laps after a
rival's pit) is removed — measured, the recorded gap series shows clean air within a median of
one lap after a rival's pit and stays dirty ≥8 laps in 20% of events, so the window granted
clean air the data never showed. Penalties now come from the gaps alone; frozen-case
recommendations do not move. Position effects measured: pits cost a median of two positions
(n = 2,807); rejoin gaps ≈ 18–20 s put rejoining cars in clean air by construction, so
`rejoin_penalty_seconds` stays 0. Undercut and position exchange with rivals remain outside a
single-driver counterfactual; the measured statistics are the evidence a multi-driver replay
would build on ([ADR 0015](../../decisions/0015-observed-gap-traffic-and-intermediate-scope.md),
[audit](../../audits/2026-12-16-position-and-intermediate.md)).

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

Step 4 addendum 2026-12-16: after the measured fresh-gain correction and observed-gap traffic
([ADR 0015](../../decisions/0015-observed-gap-traffic-and-intermediate-scope.md)) the optimal-
call share is 2.3% (42 of 1,814) and median time lost 1.76 s. The INTERMEDIATE exclusion leaves
the counts unchanged (1,814 graded / 717 ungraded): no recorded 2023–25 stop has an
INTERMEDIATE decision tyre, so the exclusion removes only the unidentifiable curve.

## 5 · The 2026 final exam

Freeze every pipeline, threshold and scenario rule from phases 1–7. Confirm OpenF1 covers the
2026 season, collect it once, run the frozen pipeline once, publish whatever the result is —
including a loss. The 2025 test split is no longer unseen (the 2026-12-15 review read it).

Done when: 2026 results are published with the frozen code and no post-hoc tuning.

Step 5 status 2026-12-16: done. OpenF1 covers 2026 (25 race sessions; the frozen schedule
excludes the two April meetings marked cancelled despite carrying timing data), 23 races were
collected once with zero failures, and the frozen pipeline ran once on the four-season manifest
under commit `60e8368` with no post-hoc tuning. Published as measured: last value wins every
horizon on the untouched season (h1 MAE 0.517; torch_gru 29.6% above it vs 4.5% on 2025), cliff
detection repeats 2025 (every model misses more of the 1,073 persistent events than it matches),
and the wear band that tied at h5–15 on 2025 wins narrowly on 2026 (MAE 1.147 vs 1.149). See
the [exam audit](../../audits/2026-12-16-2026-exam.md) and the
[results report](../../reports/final-results.md).

## Small gaps to close along the way

- Persist trained weights: closed 2026-12-16 — `tyrecliff compare` writes
  `artifacts/comparison-weights.pt` (state dicts plus the architecture needed to rebuild them)
  and `tyrecliff recurrent` writes `artifacts/recurrent-weights.npz` (weights, heads and
  framing scalars); both reload for inference with round-trip tests.
- CI coverage for `web/` (build + parity tests): closed earlier — the Checks workflow runs
  `npm ci`, `npm test` and `npm run build` on every push.
- A LICENSE file: still open.
- Multiple seeds for ablations: closed 2026-12-16 — ablation variants fit seeds 42–44 (720
  curve rows); plots and the results table show seed means with spreads up to 0.13 s, and the
  single-seed track-temperature verdict is superseded in the results report.
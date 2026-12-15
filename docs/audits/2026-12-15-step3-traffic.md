# Audit · Step 3: gap-to-car-ahead, traffic covariate and the old-tyre branch

- Date: 2026-12-15 · Phase: review plan step 3, [phase 7](../plans/phases/phase-7-wear-and-report-card.md)
- Scope: collect OpenF1 interval data (gap to the car ahead) for the 70-race collection, join it
  to laps, add dirty-air nuisance columns to the wear fit, and give the strategy simulator an
  old-tyre degradation rate so stop laps can have an interior optimum. Undercut responses and
  calibrated risk remain open phase-7 work.
- Commands and observed results:
  - `.venv/Scripts/python.exe backfill_gaps.py` writes gaps.csv into every race zip.
  - `.venv/Scripts/python.exe -m tyrecliff wear --output artifacts/wear.json` refits with traffic.
  - `cd web && npm test` keeps Python/TypeScript simulator parity at 1e-9 with the new
    degradation scenarios.

## Method

OpenF1 publishes `/intervals`: timestamped rows with `interval` (gap to the car ahead in
seconds) and `gap_to_leader`, but no lap number. `backfill_gaps.py` joins them to laps on the
elapsed-time timeline: each interval row belongs to the lap whose start precedes its timestamp,
with the session start taken from the sessions endpoint. Lapped-car rows carrying "+1 LAP"
instead of seconds are skipped. Zips already carrying gaps.csv are untouched, so reruns are
cheap. The wear pipeline reads gaps.csv per race zip and sets two nuisance flags per lap:
`dirty_air` (gap < 2 s) and `very_close` (gap < 1 s); laps without gap data carry neither.

The flags enter the two-way fixed-effects design as columns so pack-running does not bias the
wear curves, and are excluded from prediction: traffic at a horizon is not forecastable and the
history level absorbs the current state.

The strategy simulator's carry-forward past the forecast horizon now degrades at
`current_degradation_seconds_per_lap` instead of holding the last forecast flat; the replay
pipeline passes it from the case file, defaulting to 0.0 — the measured worn-tyre slope, since
fuel burn-off cancels tyre wear in this collection. Parity fixtures were regenerated from the
Python simulator with degradation scenarios at 0.04 / 0.08 / 0.12 s/lap.

## Results

| Measure | Value |
| --- | --- |
| Races with gaps.csv | 70 of 70 (`backfill_gaps.py`: 54 + 16 patched, 0 failed) |
| Joined gap rows | 70,924 |
| Laps within 2 s of the car ahead | 37,192 (52.4%) |
| Laps within 1 s | 22,820 (32.2%) |
| Dirty-air coefficient | +0.134 s (gap < 2 s) |
| Very-close coefficient | +0.188 s (gap < 1 s) |
| Fuel slope from cell effects | −0.0613 s/lap |

With the traffic covariate and the fuel slope, the wear model's h5–15 test MAE is 0.952 s
against 0.946 s for last value (7 of 11 horizons won on MAE, 0 of 11 on RMSE) — see the
[step-2 audit](2026-12-15-step2-wear-model.md) for the full table.

Old-tyre degradation replay (frozen cases at the measured ~1.3 s fresh gain, last-value
forecaster), recommended stop per pit loss in {20, 23, 26} s:

| Case | deg 0.00 | deg 0.03 | deg 0.06 | deg 0.10 |
| --- | --- | --- | --- | --- |
| Spanish GP | lap 37 | lap 37 | lap 37 | lap 37 |
| Emilia Romagna GP | lap 36 or stay | lap 36 | lap 36 | lap 36 |
| Canadian GP | lap 41 | lap 41 | lap 41 | lap 41 |

## Reading the numbers

- **The degradation parameter works on verdicts, not on stop laps.** Emilia flips from a mixed
  stay/pit recommendation to pitting once the old-tyre branch degrades at 0.03 s/lap, but every
  recommended stop lap remains the earliest feasible one at every rate. With worn-net pace
  measured ≈ 0 (fuel burn-off cancels tyre wear) and fresh-net pace positive, the benefit per
  swapped lap never reverses inside the horizon, so no non-negative degradation rate produces
  an interior optimum. A genuine stop window needs undercut and track-position effects, or a
  wear curve whose fresh/worn slope structure differs from what this collection measures; both
  remain open phase-7 work.
- **Traffic identification is credible in sign and scale**: +0.134 s at <2 s and +0.188 s at
  <1 s are the right direction and plausible magnitude for a lap-start gap proxy (OpenF1
  `interval` is the gap at lap start, not a time-average in dirty air).
- **The join is conservative**: rows whose timestamp falls between lap windows or carries
  "+1 LAP" are skipped; 990–1,117 joined laps per race against ~1,100 eligible laps.
- **Parity holds**: regenerated fixtures include degradation scenarios at 0.04/0.08/0.12 s/lap
  and the TypeScript port matches Python at 1e-9 (`npm test`, 3/3).

## Second pass: traffic penalties, clean air, windows and break-even

- Date: 2026-12-15 · same scope, extended to the simulator and report card (ADR 0011).
- `strategy/traffic.py` charges per-lap dirty-air penalties from `gaps.csv` (`Interval`;
  +0.134 s under 2 s, +0.188 s under 1 s, additive) on both branches and zeroes them for
  three laps after a rival inside our traffic pits; `rejoin_penalty_seconds` /
  `rejoin_window` charge stop branches for rejoining in traffic (default off).
- Old-tyre carry-forward degrades at the wear-curve secant slope at the decision tyre age
  (span five, capped at knot 40, clipped at zero) in `replay_case` and the report card.
- Report card: `best_window` = contiguous stop laps within 0.5 s of the best-stop total;
  `breakeven_pit_loss_s` = stay-out minus the best stop's loss-free total.

| Measure | Value |
| --- | --- |
| Graded stops | 1,814 |
| Recommended stay-out | 506 (was 1,060 under flat carry) |
| Stop-recommended grades | 1,308, of which 771 interior |
| Median best-stop window | 5 laps (max 10) |
| Median break-even, stop-recommended | 49.5 s vs 20–26 s grid |
| Stops never paying at grid losses | 28% |
| Optimal-call share / median time lost | 2.2% / 1.8 s (was 0.7% / 5.7 s) |
| Frozen-case break-even (Spain / Imola / Canada) | 17.4 / −6.1 / 8.5 s → stay-out |
| Parity scenarios | 8, TypeScript at 1e-9 (`npm test` 3/3) |

Reading: the curve-slope carry plus traffic penalties restores interior stop windows on the
collection — most earliest-first stops under the flat carry were an artefact of flat old-tyre
pace — and break-even quantifies when pitting pays against measured quantities. The frozen
cases stay stay-out: their recorded calls were positional, and the one-stop time model says
so rather than manufacturing a window. Undercut remains open phase-7 work.
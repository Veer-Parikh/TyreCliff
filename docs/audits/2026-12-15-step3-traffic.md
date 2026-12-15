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
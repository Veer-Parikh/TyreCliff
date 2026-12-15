# Audit · Step 1 corrections: fresh-tyre gain, cliff labels, model target

- Date: 2026-12-15 · Phase: post-review correction, plan step 1 of [phase 7](../plans/phases/phase-7-wear-and-report-card.md)
- Scope: re-derive the three headline findings challenged in the 2026-12-15 external review from the 70-race OpenF1 collection before any conclusion is republished. Nothing here changes a model; it changes what the data supports claiming.
- Commands and observed results:
  - `.venv/Scripts/python.exe audit_corrections.py` writes [artifacts/step1-audit.json](../../artifacts/step1-audit.json): every number below, recomputed from `data/raw` and `data/processed/dataset.json` in one pass.
  - `.venv/Scripts/python.exe -m tyrecliff baseline --output artifacts/baselines-delta.json --target-mode delta` for the delta-framing check.
  - Eligibility matches `tyrecliff.prep.laps`: green flag only, no pit in/out laps, valid accurate times, not generated or deleted, tyre metadata present.

## Findings

### 1. Fresh-tyre gain is ~1.3 s, not 0.0 s

Difference-in-differences at every real stopover: mean of the three laps before the stopover minus mean of the second-to-fourth clean laps after it, minus the same quantity averaged over rivals who neither stopped nor had a stint change inside the window. Stops touching a caution lap (TrackStatus != 1 anywhere in either window) are excluded because the status column lags SC deployments and slow laps would enter the windows.

| Season | Stops | Median gain | Mean | p25–p75 |
| --- | --- | --- | --- | --- |
| 2023 | 361 | 1.290 s | 1.271 s | 0.873–1.749 |
| 2024 | 430 | 1.416 s | 1.329 s | 0.894–1.905 |
| 2025 | 362 | 1.302 s | 1.248 s | 0.686–1.816 |

The frozen case assumption ("training fresh-step advantage, clipped to [0, 2] s") evaluated to ~0.0 s for the three held-out cases. The reviewer's 1.17 s (2023) and 1.27–1.37 s (2024–25) are confirmed in magnitude.

### 2. With the measured gain, two of three cases flip to pitting

Replaying the frozen cases with `first_lap_seconds` lowered by the season median gain, under both the pre-registered linear forecaster and last value:

| Case | Frozen (gain 0) | Corrected linear | Corrected last value |
| --- | --- | --- | --- |
| Spain 2025/9 driver 12 | stay out | **pit lap 37** at 20/23/26 s loss | **pit lap 37** at all losses |
| Imola 2025/7 driver 4 | stay out | stay out | pit lap 36 only at 20 s loss |
| Canada 2025/10 driver 4 | stay out | stay out | **pit lap 41** at all losses |

Every flip recommends the earliest feasible stop lap. That is not a simulator bug: the measured worn-tyre slope is ≈0 (median −0.003/−0.001/−0.007 s/lap for age ≥ 12, because fuel burn-off cancels tyre wear), so the old-tyre branch carries the forecast flat past the horizon and the benefit of swapping laps grows with the number swapped until fresh-tyre degradation dominates. An interior optimum therefore needs a real wear curve; until phase 7 supplies one, the simulator's stop-lap ranking must be read as "earliest stop wins under flat old-tyre pace".

### 3. Half of the observed "cliffs" recover on the same tyres

Of 448 test-split observed cliffs, 219 (49%) return to within 0.5 s of the pre-cliff median on the same stint within five laps — worn tyres rarely do that, so those windows are traffic, mistakes or caution artefacts, not tyre cliffs. 229 persist; 85 (19%) are persistent with no other driver slowing in the window (driver-specific proxy). Re-scoring detection with recovered windows demoted to negatives over the stored 725,872 predictions:

| Model | Matched (original → persistent) | Missed | False alarms | Onset MAE (original → persistent) |
| --- | --- | ---: | ---: | --- |
| torch_gru | 45 → 26 | 203 | 195 | 0.133 → 0.038 |
| torch_lstm | 44 → 26 | 203 | 202 | 0.136 → 0.077 |
| temporal_transformer | 31 → 21 | 208 | 384 | 0.194 → 0.143 |
| last_value | 93 → 65 | 164 | 423 | 0.108 → 0.062 |
| linear_trend | 126 → 73 | 156 | 878 | 0.238 → 0.192 |
| gradient_boosting | 69 → 37 | 192 | 1,279 | 0.275 → 0.189 |
| scratch_rnn | 78 → 45 | 184 | 1,347 | 0.321 → 0.311 |
| scratch_lstm | 97 → 60 | 169 | 1,961 | 0.320 → 0.267 |

The original table counted recoverable traffic events as detections; on persistent cliffs every model misses more than it matches.

### 4. The forecast ranking is partly a framing artefact

`pace_offset` is fitted on 2023 training laps per (track, driver) and reused unchanged for 2024–25 windows; `gradient_boosting` and every sequence model fit against it while `last_value` and `linear_trend` predict absolute seconds. A boosted lag model trained on the delta from the last observed lap removes the stale level entirely.

Delta-target run (`--target-mode delta`, artifacts/baselines-delta.json), pooled over compounds and horizons:

| Split / model | Original MAE / RMSE | Delta MAE / RMSE |
| --- | --- | --- |
| test / gradient_boosting | 0.757 / 1.494 | **0.436 / 1.048** |
| test / last_value | 0.441 / 1.068 | 0.441 / 1.068 |
| test / linear_trend | 1.360 / 5.077 | 1.360 / 5.077 |
| validation / gradient_boosting | 0.799 / 1.549 | **0.508 / 1.423** |
| validation / last_value | 0.529 / 1.491 | 0.529 / 1.491 |
| validation / linear_trend | 1.167 / 4.157 | 1.167 / 4.157 |

Under the delta framing the boosted lag model beats last value on both splits and on RMSE; the reviewer's 0.406 s test MAE is a little more optimistic than our 0.436 s (different feature set), but the direction and the win are reproduced. "Last value beats every model" was an artefact of the offset framing, not of the learners.

## Remaining verification

- Delta-target ranking of the six sequence models (not retrained yet; phase 7).
- Cliff-risk calibration and traffic-aware labels (phase 7).
- 2026 as an untouched final exam (phase 7).
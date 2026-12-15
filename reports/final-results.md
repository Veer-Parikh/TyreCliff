# TyreCliff results report

**Status as of 2026-12-14.** The full pipeline has run on real data: 70 races collected from OpenF1 for 2023–2025 ([ADR 0006](../docs/decisions/0006-openf1-data-source.md)), 50,293 prepared windows, eight forecasters scored on 45,098 paired held-out test windows each, and three historical pit-strategy replays. [Collection audit](../docs/audits/2026-12-14-openf1-collection.md) · [Strategy audit](../docs/audits/2026-12-14-historical-strategy.md)

## Evaluation protocol

The forecast is made at the end of an observed lap. The input consists of five consecutive eligible laps within the same stint. The targets are one to three laps ahead when those laps are observable in the same stint. The split uses 2023 for training, 2024 for validation and 2025 for testing, with each race intact. Pace offsets and feature scaling use training data only. All eight forecasters are scored on exactly the same eligible keys within each split and horizon. Race data comes from OpenF1; per-lap track status is derived from race-control messages. [Preparation protocol](../docs/decisions/0003-preparation-and-baselines.md) · [Comparison plan](../docs/plans/phases/phase-5-model-comparison.md)

## Dataset coverage

- Manifest `data/raw/manifest-2023-2024-2025.json`: 70 snapshots (2023: 22, 2024: 24, 2025: 24), zero failures, source `openf1/1`. The 2023 season has 22 races because the Emilia Romagna Grand Prix was cancelled in May 2023.
- Dataset `90f384ddfcfa6a168f446bb275118502628e34b2d2e77c061beb9db1d6da5c6d`, split `6e3127249f873bc874085e9dea0c3b060cdb25bc96a54333c9922316a4087e7d`. 77,373 laps became 50,293 windows: 15,164 train, 17,730 validation, 17,399 test.
- Exclusions: 5,071 non-green or unknown track status, 2,531 pit-in, 2,561 pit-out, 277 missing or invalid times, 226 missing tyre metadata.
- Cliff labels (threshold 1.0 s above the history median): 284 observed in train, 509 in validation, 448 in test; 3,500 / 3,652 / 3,442 censored; the remainder negative.
- Track-temperature history is observed for 100% of windows in every split.
- Environment: scikit-learn 1.10.0, NumPy 2.5.5, torch 2.15.0+cpu. Baseline boosting: 100 iterations, 15 leaves, learning rate 0.08, seed 42. Scratch recurrent: hidden 16, batch 128, learning rate 0.01, 20 epochs, seed 42. Comparison: width 16, batch 128, Adam, learning rate 0.003, 20 epochs, seed 42; normalization center −0.887, scale 4.717 (train-only).

## Paired forecast accuracy

Test split, weighted over compounds and horizons, 45,098 paired windows per model:

| Forecaster | Validation MAE (s) | Validation RMSE (s) | Test MAE (s) | Test RMSE (s) |
| --- | ---: | ---: | ---: | ---: |
| Last value | 0.529 | 1.491 | **0.441** | **1.068** |
| Linear trend | 1.167 | 4.157 | 1.360 | 5.077 |
| Gradient boosting | 0.799 | 1.549 | 0.757 | 1.494 |
| Scratch RNN | 0.823 | 1.551 | 0.735 | 1.398 |
| Scratch LSTM | 1.107 | 2.061 | 1.036 | 1.837 |
| PyTorch GRU | 0.594 | 1.164 | 0.483 | 1.089 |
| PyTorch LSTM | **0.580** | **1.119** | 0.498 | 1.141 |
| Temporal Transformer | 0.587 | 1.187 | 0.553 | 1.327 |

Last value leads test MAE and RMSE; the PyTorch LSTM owns validation RMSE (1.119 s vs 1.491 s) but does not hold that edge on test (1.141 s vs 1.068 s). Linear trend is worst everywhere: extrapolating a five-lap slope amplifies noise, and its error grows with the horizon (test RMSE 3.11 → 4.93 → 6.79 s across horizons 1–3). The PyTorch models are the consistent runners-up (test MAE 0.48–0.55 s). By compound, INTERMEDIATE is hardest for every model (last-value MAE 0.783 s; linear trend RMSE 11.42 s). Errors grow monotonically with horizon for all models.

## Short versus long stints

The bucket boundary is the validation median stint length, 28 laps, fixed from validation coverage before computing test bucket errors. Test split, weighted MAE/RMSE:

| Forecaster | Short (≤28 laps) MAE | Short RMSE | Long (>28) MAE | Long RMSE |
| --- | ---: | ---: | ---: | ---: |
| Last value | **0.413** | **1.225** | **0.465** | **0.919** |
| Linear trend | 1.749 | 6.463 | 1.041 | 3.557 |
| Gradient boosting | 0.690 | 1.610 | 0.812 | 1.391 |
| Scratch RNN | 0.668 | 1.527 | 0.791 | 1.284 |
| Scratch LSTM | 0.939 | 1.897 | 1.116 | 1.786 |
| PyTorch GRU | 0.447 | 1.259 | 0.513 | 0.927 |
| PyTorch LSTM | 0.463 | 1.331 | 0.526 | 0.959 |
| Temporal Transformer | 0.534 | 1.600 | 0.569 | 1.050 |

Last value wins both buckets; the PyTorch models are close behind. Every model is more accurate on long stints than short ones (last value RMSE 0.919 s vs 1.225 s): short-stint windows sit nearer stint transitions and the cutoff noise dominates. Linear trend degrades most on short stints, where a five-lap slope is the noisiest estimate of the underlying trend.

## Ablations and gradients

Validation RMSE at the final epoch (20), single seed, no early stopping; variants apply to the sequence models only. Differences below roughly 0.05 s are within epoch-to-epoch curve noise.

| Variant | PyTorch GRU | PyTorch LSTM | Temporal Transformer |
| --- | ---: | ---: | ---: |
| Base (history 5, width 16) | 1.164 | **1.118** | 1.187 |
| Shorter history (2–3 laps) | 1.393 | 1.417 | 1.388 |
| Narrower hidden (8) | 1.288 | 1.390 | 1.295 |
| Fuel proxy channel | 1.607 | 1.709 | 1.250 |
| Track temperature channel | 1.330 | 1.189 | **1.124** |

Weather coverage is 100%, so both covariate channels are scored on every window. History length and width both matter: halving either degrades every model. The lap-number fuel proxy hurts all three models at this width and epoch budget — the residual history already carries the signal the proxy would add. Track temperature is mixed: it helps the Transformer (1.187 → 1.124 s) and hurts the recurrent models, plausibly because a two-channel input dilutes their narrower state.

Input gradients on the longest validation stints (78 laps, 330 windows), mean |∂ŷ₁/∂input| per lap offset from −4 to 0:

| Model | −4 | −3 | −2 | −1 | 0 (most recent) |
| --- | ---: | ---: | ---: | ---: | ---: |
| PyTorch GRU | 0.012 | 0.020 | 0.041 | 0.111 | 1.051 |
| PyTorch LSTM | 0.023 | 0.038 | 0.055 | 0.069 | 0.939 |
| Temporal Transformer | 0.016 | 0.045 | 0.088 | 0.135 | 0.795 |

Roughly 80–90% of the next-lap sensitivity sits on the most recent lap for every model. That recency dominance is the mechanism behind last value's MAE lead: the sequence models spend capacity re-learning what one number already provides.

## Cliff detection

Test split, 448 observed cliff windows, summed over compounds. Censored windows (3,442) are excluded from classification. A window is matched when the model's forecast prefix and the actual both show an onset; onset error is in laps.

| Forecaster | Matched | Missed | False alarms | Onset MAE (laps) |
| --- | ---: | ---: | ---: | ---: |
| Last value | 93 | 355 | 395 | **0.108** |
| Linear trend | 126 | 322 | 825 | 0.238 |
| Gradient boosting | 69 | 379 | 1,247 | 0.275 |
| Scratch RNN | 78 | 370 | 1,314 | 0.321 |
| Scratch LSTM | 97 | 351 | 1,924 | 0.320 |
| PyTorch GRU | 45 | 403 | **176** | 0.133 |
| PyTorch LSTM | 44 | 404 | 184 | 0.136 |
| Temporal Transformer | 31 | 417 | 374 | 0.194 |

Two detector regimes emerge. The PyTorch models are conservative: few false alarms (176–184 against 448 events) but the lowest match counts and onset errors around 0.13 laps when they do fire. The trend-extrapolating models (linear trend, boosting, scratch networks) fire constantly — scratch LSTM raises 1,924 false alarms — because predicted continued degradation crosses the 1.0 s threshold on stable stints. Last value sits in between with the best onset accuracy (0.108 laps). Miss rates are high everywhere (79–93%): detecting a 1.0 s slowdown three laps ahead is genuinely hard, and the threshold and model choice trade misses against false alarms rather than eliminating them.

## Historical strategy replays

Three held-out 2025 cases, frozen in `artifacts/pit-strategy-cases.json` before any replay, selected by structural rules only (test split; 12–30 laps remaining; tyre age 6–15 at the cutoff; exactly one recorded stop remaining; history spanning at most 10 s to reject laps whose caution OpenF1's flag feed missed).

| Case | Cutoff | Scheduled | Recorded stop | Fresh scenario |
| --- | ---: | ---: | ---: | --- |
| Spanish GP 2025/9, driver 12 | 36 | 66 | 48 | 80.728 s + 0.0219 s/lap (MEDIUM) |
| Emilia Romagna GP 2025/7, driver 4 | 35 | 63 | 45 | 80.048 s + 0.0315 s/lap (HARD) |
| Canadian GP 2025/10, driver 4 | 40 | 70 | 45 | 74.725 s + 0.0219 s/lap (MEDIUM) |

Assumptions: the fresh first lap anchors at the driver's last eligible pre-cutoff lap minus the training fresh-step advantage, which measured 0.000 s for every compound (within-stint early-vs-mid pace differences are dominated by fuel burn-off and traffic, not isolable); degradation is the 75th percentile of 2023 within-stint drift; the pit-loss grid [20, 23, 26] s brackets the median 23 s of 220 measured 2024 OpenF1 pit durations; the forecaster is the pre-registered ADR 0005 linear baseline.

| Case | Pit loss | Selected | Gain vs recorded (s) |
| --- | ---: | --- | ---: |
| Spanish GP, driver 12 | 20 / 23 / 26 | Stay out | +17.99 / +20.99 / +23.99 |
| Emilia Romagna GP, driver 4 | 20 / 23 / 26 | Stay out | +163.10 / +166.10 / +169.10 |
| Canadian GP, driver 4 | 20 / 23 / 26 | Stay out | +34.64 / +37.64 / +40.64 |

Under the frozen assumptions, staying out wins every case at every pit loss. Two findings qualify that result:

- **The forecaster matters more than the pit loss.** Re-running the same cases with a last-value forecaster keeps the stay-out recommendation but shrinks the margins to +23–33 s; the Emilia replay collapses from +163 s to +27 s. The linear adapter extrapolates a steep negative trend on that window (a 110 s caution-era lap passed the sanity band's neighbours) and projects implausibly fast laps for 25+ laps — the same failure the accuracy comparison measured.
- **The recorded stops need a stronger fresh-tyre assumption to be optimal.** At a 23 s pit loss, any stop beats staying out only when the fresh first lap is about 1.0–1.4 s faster than the frozen anchor (79.63 / 78.65 / 73.73 s). The training data could not substantiate a fresh-step that large, so within this model the recorded decisions are not explained by pit-versus-stay timing alone.

The replay omits undercuts, degradation acceleration beyond the horizon, traffic and neutralizations, and two of the three drivers retired before the scheduled distance (the counterfactual still runs to it). Strategy conclusions are conditional on the scenario assumptions, not measurements. [Replay assumptions](../docs/decisions/0005-pit-strategy-replay.md) · [Notebook](../notebooks/pit-strategy.ipynb) (historical mode, executed output saved)

## Fixture walkthrough

The forecast fixture uses one synthetic race in each of three seasons, one driver and one compound. Each held-out split contains three next-lap targets, two two-lap targets and one three-lap target per model. The comparison artifact contains 96 forecast rows across eight models and two held-out splits. The following slice is the one-epoch fixture test output for SOFT tyres, an eight-lap stint and the next-lap horizon. It verifies that the table can be generated and paired. The sample supports no model ranking for real races. [Fixture test](../tests/integration/test_preparation_baselines.py)

| Forecaster | Windows | MAE (s) | RMSE (s) |
| --- | ---: | ---: | ---: |
| Last value | 3 | 0.667 | 1.155 |
| Linear trend | 3 | 1.000 | 1.227 |
| Histogram gradient boosting | 3 | 20.000 | 20.000 |
| Scratch RNN | 3 | 22.234 | 22.234 |
| Scratch LSTM | 3 | 21.699 | 21.699 |
| PyTorch GRU | 3 | 21.809 | 21.809 |
| PyTorch LSTM | 3 | 20.766 | 20.766 |
| Temporal Transformer | 3 | 21.759 | 21.759 |

The strategy notebook also ships three synthetic scenarios exercising the decision mechanics: a break-even case (Airport), a stop-favoring case (Harbour) and a stay-out case (Hills), with the pit-loss sensitivity figure in `reports/assets/fixture-pit-strategy-sensitivity.png`. [Scenario inputs](../tests/fixtures/pit_strategy.json) · [Strategy audit](../docs/audits/2026-12-14-pit-strategy.md)

## Reproduction

```powershell
.\.venv\Scripts\python.exe -m tyrecliff collect --from-season 2023 --to-season 2025
.\.venv\Scripts\python.exe -m tyrecliff prepare
.\.venv\Scripts\python.exe -m tyrecliff baseline
.\.venv\Scripts\python.exe -m tyrecliff recurrent
.\.venv\Scripts\python.exe -m tyrecliff compare --ablations
.\.venv\Scripts\python.exe -m tyrecliff plot-comparison
.\.venv\Scripts\python.exe -m pytest -q
```

`collect` reuses existing snapshots, so reruns retry only missing races. The notebook runs in historical mode against `data/processed/dataset.json` and `artifacts/pit-strategy-cases.json`; set `fixture_mode = True` for the synthetic run. [Collection runbook](../docs/runbooks/collect-races.md) · [Preparation and baselines](../docs/runbooks/prepare-and-baseline.md)

## Limitations

The cliff label detects a persistent slowdown relative to recent pace and can also reflect traffic, weather or other race effects. The fuel feature is a lap-number proxy, and the ablation measured it as unhelpful at the tested width. Track status is derived from OpenF1 race-control messages, whose feed has documented gaps (the Spa 2024 red flag and an Imola 2025 safety-car lap passed as green); the case-selection sanity band mitigates this for replays but not for scoring. OpenF1 also publishes occasional records without timestamps (retained and excluded) and phantom one-lap stints (dropped). Ablations are single-seed with fixed epochs and no early stopping. The strategy model uses a fixed-cutoff linear forecast and holds its last predicted pace beyond the forecast horizon; fresh-tyre pace and pit loss are scenario assumptions. The replay omits traffic, competing strategies, neutralizations, compound rules and multiple future stops. Modeled differences require stronger assumptions than a paired forecast error comparison. [Covariate decision](../docs/decisions/0004-sequence-covariates.md) · [Strategy decision](../docs/decisions/0005-pit-strategy-replay.md) · [Source decision](../docs/decisions/0006-openf1-data-source.md)
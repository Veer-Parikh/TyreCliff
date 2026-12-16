# TyreCliff results report

**Status as of 2026-12-14.** The full pipeline has run on real data: 70 races collected from OpenF1 for 2023–2025 ([ADR 0006](../docs/decisions/0006-openf1-data-source.md)), 50,293 prepared windows, eight forecasters scored on 45,098 paired held-out test windows each, and three historical pit-strategy replays. [Collection audit](../docs/audits/2026-12-14-openf1-collection.md) · [Strategy audit](../docs/audits/2026-12-14-historical-strategy.md)

**Corrected 2026-12-15** after an external review: the fresh-tyre gain, the cliff label and the model-target framing were re-derived from the raw collection. The corrected headlines are in the sections below; method and full numbers in the [correction audit](../docs/audits/2026-12-15-step1-corrections.md).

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

Test split, pooled over compounds and horizons (90,196 window-horizon pairs per model).
Absolute column: pace-offset framing, three-seed ensemble, each seed's weights at its best
validation epoch. Delta column: the same protocol regressing lap times against the last
observed lap (ADR 0013). Last value is framing-invariant.

| Forecaster | Absolute MAE | Absolute RMSE | Delta MAE | Delta RMSE | Delta Δ MAE vs last value [95% CI] |
| --- | ---: | ---: | ---: | ---: | --- |
| Last value | 0.441 | 0.930 | 0.441 | 0.930 | — |
| Linear trend | 1.360 | 4.087 | 1.360 | 4.087 | — |
| Gradient boosting | 0.757 | 1.324 | 0.436 | 0.906 | — |
| Scratch RNN | 0.735 | 1.251 | 0.447 | 0.937 | — |
| Scratch LSTM | 1.036 | 1.651 | 0.444 | 0.933 | — |
| PyTorch GRU | 0.502 | 0.967 | 0.426 | 0.888 | −0.015 [−0.018, −0.012] |
| PyTorch LSTM | 0.502 | 0.979 | 0.425 | 0.890 | −0.016 [−0.018, −0.013] |
| Temporal Transformer | 0.538 | 1.003 | 0.421 | 0.869 | −0.020 [−0.023, −0.018] |

Under absolute framing every learned model loses to last value (paired differences +0.060 to
+0.097 with CIs excluding zero); under delta framing all three sequence models win
significantly, the transformer by 4.5% (0.421 vs 0.441). Delta framing also collapses the
scratch models' errors (RNN 0.735 → 0.447, LSTM 1.036 → 0.444): removing the stale 2023-fitted
pace level removes most of their disadvantage. Seed spread under delta is 0.012–0.027 s on
horizon-1 MAE (transformer 0.083 s under absolute framing), so the ensemble and the paired CI,
not any single seed, carry the headline. Linear trend is framing-invariant and worst
everywhere: extrapolating a five-lap slope amplifies noise. Errors grow monotonically with
horizon for all models.

**Framing check (2026-12-15, extended 2026-12-16).** The 2026-12-15 correction showed delta
framing reversing the boosting headline; this run extends it to the sequence models under the
frozen protocol (validation-selected epochs, three-seed ensemble) and confirms the reversal is
not a boosting artefact: every sequence model now beats last value with a paired CI excluding
zero. The 2026 exam was run under the pre-delta frozen protocol and is not re-run here.

## Short versus long stints

The bucket boundary is the validation median stint length, 28 laps, fixed from validation
coverage before computing test bucket errors. Delta framing, three-seed ensemble, test split:

| Forecaster | Short (≤28 laps) MAE | Short RMSE | Long (>28) MAE | Long RMSE |
| --- | ---: | ---: | ---: | ---: |
| Last value | 0.413 | 1.225 | 0.465 | 0.919 |
| Linear trend | 1.749 | 6.463 | 1.041 | 3.557 |
| Gradient boosting | 0.416 | 1.232 | 0.453 | 0.869 |
| Scratch RNN | 0.417 | 1.228 | 0.471 | 0.930 |
| Scratch LSTM | 0.413 | 1.225 | 0.469 | 0.925 |
| PyTorch GRU | 0.400 | 1.210 | 0.448 | 0.859 |
| PyTorch LSTM | 0.396 | 1.207 | 0.450 | 0.867 |
| Temporal Transformer | **0.393** | **1.201** | **0.444** | **0.827** |

Under delta framing all three sequence models beat last value in both buckets, and the
long-stint advantage persists for every model (last value RMSE 0.919 s vs 1.225 s): short-stint
windows sit nearer stint transitions and cutoff noise dominates. Linear trend degrades most on
short stints, where a five-lap slope is the noisiest estimate of the underlying trend.

## Ablations and gradients

Validation RMSE at the final epoch (20); each seed's reported weights come from its best
validation epoch (selection never touches the test split); variants apply to the sequence
models only and are means over three seeds (42–44). Differences below 0.1 s are within seed
noise. This table supersedes both the single-seed and the no-selection versions.

| Variant | PyTorch GRU | PyTorch LSTM | Temporal Transformer |
| --- | ---: | ---: | ---: |
| Base (history 5, width 16) | 1.239 | **1.122** | 1.205 |
| Shorter history (2–3 laps) | 1.421 | 1.408 | 1.322 |
| Narrower hidden (8) | 1.368 | 1.363 | 1.236 |
| Fuel proxy channel | 1.470 | 1.659 | 1.281 |
| Track temperature channel | 1.349 | 1.263 | **1.169** |

Shorter history degrades every model (+0.12 to +0.29 s). Narrower hidden costs the recurrent
models (+0.13, +0.24) but leaves the transformer within noise (+0.03). The fuel proxy hurts the
recurrent models (GRU +0.23, LSTM +0.54) while leaving the transformer within noise (+0.08):
the residual history already carries what the proxy would add. Track temperature stays within
noise for the transformer (−0.04 s) and costly for the recurrent models (+0.11, +0.14 s); no
covariate channel earns its place at this width and epoch budget.

Input gradients on the longest validation stints (78 laps, 330 windows), mean |∂ŷ₁/∂input| per
lap offset from −4 to 0, from the seed-42 best-epoch weights:

| Model | −4 | −3 | −2 | −1 | 0 (most recent) |
| --- | ---: | ---: | ---: | ---: | ---: |
| PyTorch GRU | 0.012 | 0.021 | 0.039 | 0.105 | 1.013 |
| PyTorch LSTM | 0.020 | 0.036 | 0.056 | 0.068 | 0.906 |
| Temporal Transformer | 0.027 | 0.036 | 0.064 | 0.089 | 0.820 |

Roughly 79–85% of the next-lap sensitivity sits on the most recent lap for every model. That
recency dominance is the mechanism behind the framing sensitivity: under absolute framing the
sequence models spend capacity re-learning the stale pace level that delta framing removes,
while last value never needed to learn it.

## Cliff detection

Test split, re-scored on persistent cliffs. The original label counted any two-lap 1.0 s slowdown above the history median as a cliff; the 2026-12-15 recovery audit found 219 of the 448 test windows return to within 0.5 s of the pre-cliff median on the same stint within five laps — worn tyres rarely recover, so those windows are traffic, mistakes or caution artefacts. Demoting recovered windows to negatives leaves 229 persistent events, 85 of them with no other-driver slowdown in the window. Censored windows (3,442) remain excluded. Matched means the model's forecast prefix and the actual both show an onset; onset error is in laps, weighted by matches.

| Forecaster | Matched | Missed | False alarms | Precision | Recall | F1 | Onset MAE (laps) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Last value | 65 | 164 | 423 | 0.133 | 0.284 | **0.181** | 0.062 |
| Linear trend | 73 | 156 | 878 | 0.077 | **0.319** | 0.124 | 0.192 |
| Gradient boosting | 37 | 192 | 1,279 | 0.028 | 0.162 | 0.048 | 0.189 |
| Scratch RNN | 45 | 184 | 1,347 | 0.032 | 0.197 | 0.056 | 0.311 |
| Scratch LSTM | 60 | 169 | 1,961 | 0.030 | 0.262 | 0.053 | 0.267 |
| PyTorch GRU | 26 | 203 | **195** | 0.118 | 0.114 | 0.116 | **0.038** |
| PyTorch LSTM | 26 | 203 | 202 | 0.114 | 0.114 | 0.114 | 0.077 |
| Temporal Transformer | 21 | 208 | 384 | 0.052 | 0.092 | 0.066 | 0.143 |

On persistent cliffs every model misses more than it matches (miss rates 72–91%). The two regimes survive the correction: the PyTorch models stay conservative — 195–202 false alarms against 229 events and onset error 0.04–0.08 laps when they fire — while trend extrapolators fire constantly (878–1,961 false alarms) because projected continued degradation crosses the threshold on stable stints. The originally published table, which counted recoverable traffic events as detections, is superseded; see the [correction audit](../docs/audits/2026-12-15-step1-corrections.md).

Precision, recall and F1 derive from the same cells: positives are the 229 persistent events and
true negatives are 13,813 demoted-plus-original negatives minus false alarms. Accuracy is not
reported: at a 2.2% base rate every model scores between 0.85 and 0.97, and the accuracy
ordering merely reproduces the false-alarm ordering rather than any detection quality. The
probabilistic companion in the next section reports Brier, log loss and AUC instead, because at
a 0.5 decision threshold no window ever fires and its precision and recall degenerate.

### Detection under one label set (2026-12-16)

The table above scores onset on the three-lap forecast prefix against the audit's persistent
labels. A cleaner comparison holds one label set fixed — persistent onset within five laps,
261 test positives frozen and 388 on the exam — and varies the detector. Each forecaster's
onset threshold is chosen on validation by F1; the conformal detector flags two consecutive
laps beyond the wear model's q95 band; the risk detector thresholds the gradient-boosted risk
model of the next section.

| Detector | Frozen test F1 | Exam test F1 |
| --- | ---: | ---: |
| Fixed 1.0 s threshold, best forecaster | 0.120 | 0.153 |
| Validation-calibrated threshold, best forecaster | **0.140** | **0.191** |
| Conformal wear-band exceedance (q95, two laps) | 0.032 | 0.044 |
| Thresholded GBM cliff risk | 0.093 | 0.130 |

Calibration buys real recall at a real cost in false alarms: on the frozen split torch_gru
moves from 6 matches at the fixed threshold to 46 at its validation-chosen 0.75 s, and
temporal_transformer from 2 to 44; seven of eight forecasters improve. But every formulation
plateaus at F1 0.03–0.19: with a 2.2–4.4% base rate and a three-lap forecast horizon,
thresholded detection of persistent cliffs is not a solved problem in this collection. The
conformal-band detector fails outright — the q95 band widens with horizon until a genuine cliff
no longer crosses it — and is rejected, not tuned. Protocol: [ADR 0014](../docs/decisions/0014-conformal-wear-intervals-and-detection-calibration.md).

## Calibrated cliff probability

Phase 7 step 2 closes cliff risk as a calibrated probability rather than a threshold label: for
each decision window, the probability that a persistent cliff (two-lap 1.0 s slowdown that does
not return within 0.5 s of the pre-cliff median inside five laps) begins within the next five
laps. A logistic fit over ten cutoff-time features (history slope and deviation, tyre age, laps
remaining, track temperature, lap number, compound) trains on the train split and is isotonic
calibrated on validation; test stays untouched. Protocol: [ADR 0012](../docs/decisions/0012-calibrated-cliff-probability.md),
measurements: [audit](../docs/audits/2026-12-16-cliff-probability.md).

| Split | n | Positives | Base rate | AUC logistic → GBM | Brier (GBM cal) | Base-rate Brier | F1 at validation threshold |
| --- | ---: | ---: | ---: | --- | --- | ---: | ---: |
| 2025 test | 11,802 | 261 | 2.21% | 0.570 → **0.685** | 0.0214 | 0.0216 | 0.093 |
| 2026 test | 8,744 | 388 | 4.44% | 0.465 → **0.650** | 0.0423 | 0.0424 | 0.133 |

The logistic of [ADR 0012](../docs/decisions/0012-calibrated-cliff-probability.md) ranked cliffs
near chance (0.570 / 0.465). The shallow capped gradient-boosted replacement, with three added
features (history spread, recent-vs-older delta, race phase), ranks them usefully on both splits,
and its validation-chosen threshold fires at recall 0.19–0.28 with precision 0.06–0.08.
Absolute probabilities stay close to the base rate — Brier is within 0.0002 of the base-rate
Brier — so the gain is ranking and triage, not calibrated magnitude: a "30% within five laps"
statement still does not exist in this collection, but a usable ordering of cliffs does.
Reliability diagrams and thresholds: [audit](../docs/audits/2026-12-16-cliff-probability.md).

<img src="assets/cliff-reliability-2025.png" alt="Reliability diagram, 2025 test split" width="420">

<img src="assets/cliff-reliability-2026.png" alt="Reliability diagram, 2026 exam split" width="420">


## Wear intervals and seeds

The wear model's intervals were under-covering: the bootstrap Z-band held 73.9% / 86.1% of test
predictions against a nominal 80 / 95. Split-conformal quantiles of the bagged prediction's
validation residuals — per horizon, seeds 42–44, 20 bootstrap replicates each — replace the
band:

| Split | Band 80 / 95 | Conformal 80 / 95 | Nominal |
| --- | --- | --- | --- |
| 2025 test | 0.739 / 0.861 | **0.812 / 0.953** | 0.80 / 0.95 |
| 2026 test | 0.693 / 0.821 | 0.736 / 0.916 | 0.80 / 0.95 |

On the frozen split conformal restores nominal coverage, mildly conservative at 80%. On the
untouched 2026 split it improves on the band by 4–10 points but still under-covers: 2025
validation residuals do not fully exchange with 2026 test residuals across a regulation change.
Multi-seed bagging confirms the point estimate is stable rather than improving it: per-seed MAE
spread is ≤ 0.0024 s frozen and ≤ 0.0009 s on exam, and bagging moves h5–15 pooled MAE by
0.0001 s frozen and 0.0010 s on exam. Accuracy itself is unchanged territory: h5–15 pooled MAE
wear 0.918 vs last value 0.907 frozen (a loss), 1.117 vs 1.121 on exam (a narrow win). The
wear model's contribution is calibrated uncertainty and long-horizon shape, not a better point
forecast. Protocol: [ADR 0014](../docs/decisions/0014-conformal-wear-intervals-and-detection-calibration.md).

## Traffic model and wear exclusions

Two closures from the position/INTERMEDIATE audit
([audit](../docs/audits/2026-12-16-position-and-intermediate.md)):

- The replay's clean-air window is gone. Measured: pits cost a median of two positions; after a
  rival ahead pits, the recorded gap series shows clean air within a median of one lap (20% of
  events stay dirty for eight or more laps), so the fixed three-lap window granted clean air
  the data never showed. Penalties now come from the recorded gaps alone; frozen-case
  recommendations do not move.
- INTERMEDIATE left the wear decomposition. 81% of inters laps run on a green or drying track;
  stratified fits show a negative drift in the wet stratum (track evolution dominates wear) and
  a physical but grip-confounded dry stratum, so no single curve is identifiable. Report-card
  counts are unchanged (1,814 graded / 717 ungraded): no recorded stop has an INTERMEDIATE
  decision tyre, so the exclusion removes only the unidentifiable curve; strategy replays carry
  INTERMEDIATE pace flat.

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
- **The recorded stops need a stronger fresh-tyre assumption to be optimal.** At a 23 s pit loss, any stop beats staying out only when the fresh first lap is about 1.0–1.4 s faster than the frozen anchor (79.63 / 78.65 / 73.73 s). The within-stint training drift could not isolate that step, but the difference-in-differences measurement below puts it squarely inside the band.

**Corrected gain (2026-12-15).** The frozen anchor assumed a 0.000 s fresh-step advantage. A difference-in-differences measurement at every real stopover in the 70-race collection — caution windows excluded, non-stopping rivals as control — puts the fresh-tyre gain at a median 1.29 / 1.42 / 1.30 s in 2023 / 2024 / 2025 (n = 361 / 430 / 362), inside the break-even band computed above. Replaying the cases with the season median gain:

| Case | Frozen (0.0 s) | Corrected, linear | Corrected, last value |
| --- | --- | --- | --- |
| Spanish GP | stay out | **pit lap 37** at 20 / 23 / 26 s | **pit lap 37** at all losses |
| Emilia Romagna GP | stay out | stay out | pit lap 36 only at 20 s loss |
| Canadian GP | stay out | stay out | **pit lap 41** at all losses |

Two of three cases flip to pitting, as the reviewer's re-analysis found. Every recommended stop is the earliest feasible lap: measured worn-tyre pace is ≈flat (fuel burn-off cancels tyre wear), so once the gain is positive, swapping laps earlier always wins until fresh-tyre degradation dominates. The replay's stop-lap ranking therefore means "earliest stop wins under flat old-tyre pace", not a genuine window; an interior optimum needs the wear curve of phase 7.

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
.\.venv\Scripts\python.exe -m tyrecliff baseline --output artifacts/baselines-delta.json --target-mode delta
.\.venv\Scripts\python.exe audit_corrections.py
.\.venv\Scripts\python.exe -m tyrecliff plot-comparison
.\.venv\Scripts\python.exe -m pytest -q
```

`collect` reuses existing snapshots, so reruns retry only missing races. The notebook runs in historical mode against `data/processed/dataset.json` and `artifacts/pit-strategy-cases.json`; set `fixture_mode = True` for the synthetic run. [Collection runbook](../docs/runbooks/collect-races.md) · [Preparation and baselines](../docs/runbooks/prepare-and-baseline.md)

## 2026 final exam

Phase 7 step 5 ran on 2026-12-16 under frozen code (commit `60e8368`): OpenF1 covers the 2026
season (25 race sessions; the two April meetings marked cancelled but carrying timing data are
excluded by the frozen schedule rule), 23 races were collected with zero failures, and the
frozen pipeline ran once on a four-season manifest — train 2023–24, validation 2025, test the
untouched 2026 season (15,220 test windows, 13,698 labelled at every horizon). Artifacts live
under `artifacts/exam/` and the 2023–25 artifacts are untouched; commands, coverage and the
full per-horizon tables are in the [exam audit](../docs/audits/2026-12-16-2026-exam.md).

Headline on the unseen test split (MAE seconds, horizon 1):

| Model | 2026 h1 | 2025 test h1 |
| --- | --- | --- |
| last_value | 0.517 | 0.377 |
| torch_lstm | 0.665 | 0.403 |
| torch_gru | 0.670 | 0.394 |
| temporal_transformer | 0.715 | 0.474 |
| linear_trend | 0.914 | 0.929 |
| gradient_boosting | 1.032 | 0.633 |

Last value wins every horizon on the untouched season; torch_gru sits 29.6% above it (4.5% on
2025) and every learned model loses. Cliff detection repeats 2025: of 1,073 persistent events no
model matches more than it misses (best: 320 matches from linear_trend at 1,841 false alarms).
The wear decomposition, which tied last value at h5–15 on 2025, wins narrowly on 2026 (MAE
1.147 vs 1.149; RMSE 3.585 vs 3.662; 1.117 vs 1.121 under bagging); its bootstrap band coverage
falls to 69.3% / 82.1% and conformal intervals recover to 73.6% / 91.6% but still under-cover
across the regulation change. The exam is published as measured: a loss for the sequence models
under the frozen protocol, a narrow win for the wear band, detection still unsolved under every
detector tried.

**Delta protocol rerun (2026-12-16).** Rerunning the same frozen 2026 split under ADR 0013
(delta framing, validation-selected epochs, three-seed ensemble) reverses the loss: the
sequence models beat last value by 0.067–0.080 s MAE (11.2–13.4% relative) with paired
bootstrap CIs excluding zero — transformer 0.519 vs 0.599 — while absolute framing stays at
+0.289 to +0.328. The gain holds on unseen data and is larger than on the frozen 2025 test
split (−0.015 to −0.020). Details and CIs: [exam audit](../docs/audits/2026-12-16-2026-exam.md).

## Limitations

The cliff label detects a two-lap slowdown relative to recent pace; the 2026-12-15 recovery audit showed 49% of test-split events recover on the same tyres within five laps, so detection tables are re-scored on persistent events only. The fuel feature is a lap-number proxy, and the ablation measured it as unhelpful at the tested width. Track status is derived from OpenF1 race-control messages, whose feed has documented gaps (the Spa 2024 red flag and an Imola 2025 safety-car lap passed as green); the case-selection sanity band mitigates this for replays but not for scoring. OpenF1 also publishes occasional records without timestamps (retained and excluded) and phantom one-lap stints (dropped). Ablations are means over three seeds with validation-selected epochs (ADR 0013); the 2026 exam was originally run single-seed at fixed epochs and rerun under the delta protocol on 2026-12-16. The strategy model uses a fixed-cutoff linear forecast and holds its last predicted pace beyond the forecast horizon; the frozen fresh-tyre advantage was superseded by a measured ~1.3 s difference-in-differences gain, which flips two of the three cases. The replay omits traffic, competing strategies, neutralizations, compound rules and multiple future stops. Modeled differences require stronger assumptions than a paired forecast error comparison. [Covariate decision](../docs/decisions/0004-sequence-covariates.md) · [Strategy decision](../docs/decisions/0005-pit-strategy-replay.md) · [Source decision](../docs/decisions/0006-openf1-data-source.md)
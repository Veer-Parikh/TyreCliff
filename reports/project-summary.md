# TyreCliff — Final Project Summary

*Completed 2026-12-15. See [final-results.md](final-results.md) for the full measurement tables and [blog-draft.md](blog-draft.md) for the narrative version.*

## What the project is

TyreCliff answers one question with measured evidence: **can we forecast F1 lap times early enough to detect tyre-degradation "cliffs" and inform the pit-or-stay decision?** It forecasts the next 1–3 laps from 5 laps of same-stint history at every lap-end cutoff, compares eight forecasters on chronologically held-out seasons, classifies cliff events, and replays one-stop pit strategies on real races — all under strict leakage discipline (cutoff-only inputs, races intact in folds, train-only normalization).

**All seven phases are complete on real data.** 70 races, 77,373 laps, 50,293 windows, 725,872 paired predictions, three historical strategy replays, published report and blog.

---

## Phase by phase

### Phase 0 — Scaffold
CLI entry point (`smoke`, `collect`, `prepare`, `baseline`, `recurrent`, `compare`, `plot-comparison`), Docker targets, structured logging, test layout (unit / integration / leakage with canaries). Everything downstream plugs into this skeleton.

### Phase 1 — Data acquisition
- **Original plan**: FastF1, 2022–2024. **Blocked**: F1 moved live timing behind F1TV account auth in October 2026 → HTTP 401; the FastF1 mirror carries no data (404); FastF1's Ergast fallback crashes on a library bug (`Session._laps`). The Bahrain pilot died with zero snapshots.
- **The pivot**: free OpenF1 API. Field coverage verified against the data contract — stints (compound, tyre age, lap ranges), laps (durations), weather (per-minute track temp), race control (flags) — then `OpenF1Source` built behind the existing `RaceSource` protocol. **Prep, features, models, evaluation untouched.** ADR 0006 supersedes ADR 0002's source and range; seasons moved to 2023–2025.
- **Real-data quirks handled** (each with a test):
  1. **No `/pit` data for 2023** → pit in/out derived from stint boundaries (verified identical to pit records on 2024).
  2. **Null `date_start` records** (2023 Australia lap 1, Pérez/Bottas) → retained, excluded downstream, visible in coverage.
  3. **Phantom one-lap stints** (Spa 2024, Vegas, Monaco) → dropped so they create no pit boundaries; >3-lap gaps fail the race as suspected truncation.
  4. **HTTP 429 throttling** → 1s pacing + exponential backoff.
  5. **Flag-feed gaps** (Spa 2024's red flag absent; an Imola 2025 safety-car lap passed as green) → documented; the strategy case-selection sanity band rejects affected windows.
- **Result: 70/70 races (22/24/24), zero failures, 77,373 laps.** Includes accounting for the cancelled 2023 Emilia Romagna GP (May 2023 floods — why 2023 has 22 races).

### Phase 2 — Cleaning, targets, splits
Eligibility exclusions (pit-in/out, non-green track status, invalid times, missing tyre metadata — never stitching across gaps), contiguous-stint windows, cliff labels with censoring, race-intact chronological folds (2023 train / 2024 validation / 2025 test), pace offsets fit on training only. **On real data: 50,293 windows (15,164 / 17,730 / 17,399); exclusions 5,071 caution + 2,531 pit-in + 2,561 pit-out + 503 metadata/time; 1,241 observed cliff events; 100% track-temperature coverage.**

### Phase 3 — Baselines
Last-value, per-stint linear trend, HistGradientBoosting on lag features — 272,202 real predictions, identical window keys as every other model.

### Phase 4 — Scratch recurrent networks
NumPy tanh-RNN and hand-written LSTM (i/f/g/o gates) with explicit BPTT. **Parity-verified against PyTorch in float64 (rtol 1e-10) plus finite-difference gradient checks.** Trained on real data: 181,468 predictions.

### Phase 5 — Eight-model comparison
PyTorch GRU / LSTM / temporal Transformer added; strict paired scoring (duplicates/missing/mismatched actuals rejected); four ablations; input-gradient visualization; validation curves. **725,872 paired predictions, 45,098 test windows per model.**

### Phase 6 — Pit strategy and publication
One-stop counterfactual simulator (fixed cutoff, stay-out vs every stop lap, fresh-tyre scenario, pit-loss grid). Three 2025 cases **frozen before any replay** (structural selection rules only); notebook switched to historical mode and executed; report and blog populated.

---

## The science — what the real data said

**Forecast accuracy (test, 45,098 windows/model):**

| Model | Val MAE | Val RMSE | Test MAE | Test RMSE |
|---|---:|---:|---:|---:|
| **last_value** | 0.529 | 1.491 | **0.441** | **1.068** |
| linear_trend | 1.167 | 4.157 | 1.360 | 5.077 |
| gradient_boosting | 0.799 | 1.549 | 0.757 | 1.494 |
| scratch_rnn | 0.823 | 1.551 | 0.735 | 1.398 |
| scratch_lstm | 1.107 | 2.061 | 1.036 | 1.837 |
| torch_gru | 0.594 | 1.164 | 0.483 | 1.089 |
| **torch_lstm** | 0.580 | **1.119** | 0.498 | 1.141 |
| temporal_transformer | 0.587 | 1.187 | 0.553 | 1.327 |

1. **Last-value wins test accuracy** — lap times are mean-reverting; "the next lap looks like this lap" beats every learner. The gradients explain why: **80–90% of next-lap sensitivity sits on the most recent lap** for every sequence model. They re-learn what one number provides.
2. **Torch LSTM owns validation RMSE (1.12s) but doesn't hold it on test** — the honest negative result the protocol was built to catch.
3. **Linear trend is worst everywhere** (test RMSE 5.08s, growing 3.1→6.8s across horizons) — five-lap slope extrapolation amplifies noise.
4. **Cliff detection splits into two regimes**: PyTorch models are conservative (176–184 false alarms vs 448 events, ~0.13-lap onset error, low recall); trend-extrapolators fire constantly (scratch LSTM: **1,924 false alarms**) because projected degradation crosses the 1.0s threshold on stable stints. Last-value: best onset MAE (0.108 laps). Miss rates are 79–93% everywhere — early cliff detection is genuinely hard.
5. **Ablations**: shorter history hurts (+0.23–0.30s), narrower hidden hurts (+0.10–0.27s), **the lap-number fuel proxy hurt all three torch models** (+0.06–0.59s), track temperature helped only the Transformer (−0.063s) and hurt the GRU (+0.166s). Single-seed caveat documented.
6. **Short vs long stints** (boundary = validation median, 28 laps, fixed before test scoring): last-value wins both; every model is more accurate on long stints (RMSE 0.92s vs 1.22s); linear trend degrades most on short stints (6.46s).

**Strategy replays** (frozen assumptions: anchor = driver's last pre-cutoff lap since the training fresh-step measured 0.000s; degradation = q75 of 2023 drift; pit-loss grid [20, 23, 26]s from 220 measured 2024 pit durations):

- **Stay-out wins all three cases at every loss** (+18–24s, +163–169s, +35–41s vs recorded stops).
- **Forecaster matters more than pit loss**: last-value swaps shrink the Imola margin 163s → 27s (the linear adapter extrapolated one 110s caution-era lap into 58-second-lap fantasy).
- **Break-even requires ~1.0–1.4s of fresh-tyre advantage** over current pace at 23s loss — more than the data could substantiate. The recorded stops aren't explained by pit-vs-stay timing alone; undercuts and degradation spikes sit outside the model. That's the honest limit of the replay, and exactly why assumptions were frozen before outcomes.

---

## Deliverables inventory

| Artifact | State |
|---|---|
| `src/tyrecliff` (7 packages, CLI) | Complete, source-agnostic seam |
| Tests | **32 passing** (unit/integration/leakage incl. parity + canaries); ruff clean |
| Data | 70 race ZIPs + manifest + `dataset.json` (IDs recorded in report; gitignored, regenerable) |
| Artifacts | baselines / recurrent / comparison JSON, validation-curve + gradient PNGs, frozen case file (gitignored) |
| Notebook | Historical mode, executed output saved, re-runnable |
| Docs | 6 ADRs, 8 audits, phase plans (all complete), runbooks, data contracts |
| Publication | `final-results.md` (full tables + limitations), `blog-draft.md` (revised) |

## Caveats to carry forward

Track status is *derived* from OpenF1's flag feed (documented gaps); ablations are single-seed with fixed epochs; scratch models were underfit at the 20-epoch default (curves still descending — a natural next experiment); strategy conclusions are assumption-conditional by design; two of three replayed drivers retired mid-race (counterfactual still ran to distance).

## Rerun it

```powershell
python -m tyrecliff collect --from-season 2023 --to-season 2025   # reuses snapshots
python -m tyrecliff prepare && python -m tyrecliff baseline
python -m tyrecliff recurrent && python -m tyrecliff compare --ablations
python -m tyrecliff plot-comparison && python -m pytest -q
```
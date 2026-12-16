# ADR 0013 · Delta framing, validation-selected epochs and seed ensembles

- Date: 2026-12-16 · Status: Accepted
- Phase: quality follow-up to the 2026-12-15 review corrections and the small-gap closes

## Context

Three weaknesses in the published comparison were measured, not assumed:

1. The absolute-pace framing fits sequence models against a pace offset fitted on 2023 laps and
   reused unchanged; delta-framed boosting already reversed the headline on the frozen splits
   (test MAE 0.436 vs 0.441 for last value), but the sequence models were never retrained under
   delta framing.
2. Headline fits were single-seed while the ablations showed seed spreads up to 0.13 s on
   final-epoch validation RMSE — the same order as the headline gaps (GRU vs last value:
   0.042 s). A single-seed ranking cannot support those gaps.
3. Epochs were fixed at 20 with no selection rule, so every model is scored at an arbitrary
   point on its learning curve.

## Decision

- `tyrecliff recurrent` and `tyrecliff compare` accept `--target-mode {pace_offset,delta}`.
  Delta framing regresses lap times against the last observed lap and feeds the same delta
  history as inputs, mirroring `baseline --target-mode delta` exactly; the offset carries the
  level back at scoring. Baseline and scratch predictions for a delta run come from the
  delta artifacts (`baselines-delta.json`, `recurrent-delta.json`).
- Each sequence model fits seeds 42–44. Headline predictions are the seed-mean ensemble;
  per-seed validation curves and per-seed test errors remain in the artifact
  (`test_error_by_seed`) so the spread is inspectable.
- Each seed's returned weights are those at its best validation RMSE epoch (selection uses
  validation only; the test split never influences any fit or selection).
- Analysis is reproducible: `analyze_framing.py` prints pooled test accuracy per framing,
  per-seed MAE spread, and paired bootstrap CIs (2,000 resamples, seed 42) of the MAE
  difference against last value.
- Both framings are published side by side. Whichever wins, and whether any paired CI
  excludes zero, is reported as measured; no test-split tuning is permitted in either run.

## Consequences

Measured 2026-12-16 on the frozen splits (`analyze_framing.py`, published in the results
report): under delta framing all three sequence models beat last value with paired bootstrap
CIs excluding zero — pooled test MAE 0.421 (transformer), 0.425 (LSTM), 0.426 (GRU) vs 0.441,
differences −0.020 [−0.023, −0.018], −0.016 [−0.018, −0.013], −0.015 [−0.018, −0.012].
Absolute framing remains significantly worse (+0.060 to +0.097). Scratch models collapse from
0.735/1.036 to 0.447/0.444 under delta. Per-seed horizon-1 MAE spread under delta is
0.012–0.027 s. The headline is now carried by the ensemble and the paired CI, not a single
seed. The 2026 exam was originally run under the pre-delta protocol; its rerun under this
protocol is reported below.

The 2026 exam rerun under this protocol (2026-12-16) holds on unseen data and amplifies:
sequence models beat last value by 0.067–0.080 s MAE (11.2–13.4% relative) with paired CIs
excluding zero, versus −0.015 to −0.020 s on the frozen 2025 test split; absolute framing
remains +0.289 to +0.328 worse. See the [exam audit](../audits/2026-12-16-2026-exam.md).
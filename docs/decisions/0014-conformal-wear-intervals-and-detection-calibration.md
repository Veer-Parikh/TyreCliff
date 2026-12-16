# ADR 0014 · Conformal wear intervals, multi-seed bagging and detection calibration

- Date: 2026-12-16 · Status: Accepted
- Phase: follow-up to the measurement review; supersedes the Z-band intervals in
  [ADR 0009](0009-wear-decomposition.md) and the fixed-threshold detection rule

## Context

Three weaknesses were measured, not assumed:

1. The wear model's 80/95% bands covered 73.9% / 86.1% of test predictions — under-covered at
   both levels — and its point fit was single-seed with no spread estimate.
2. Cliff detection plateaued at F1 ≤ 0.181 under a fixed 1.0 s onset threshold, with every
   formulation trading precision against recall along the same frontier.
3. The cliff-risk logistic scored AUC 0.57 on the frozen test split and 0.47 on the untouched
   2026 exam — no usable ranking.

## Decision

- **Multi-seed bagging.** `tyrecliff wear --seeds 42,43,44` refits 20 bootstrap replicates per
  seed; the bagged mean prediction is reported beside the single full fit, and per-seed MAE
  spread is published so stability is measurable, not asserted.
- **Conformal intervals.** Split-conformal quantiles of the bagged prediction's residuals on the
  validation split, per horizon, replace the Z-band as the reported interval; the bootstrap band
  is kept in the artifact for comparison. Coverage is then a held-out property, not a tuning knob.
- **Detection calibration.** Each forecaster's onset threshold is chosen on validation by
  argmax F1 over {0.5, 0.75, 1.0, 1.25, 1.5, 2.0} s and stored in the comparison artifact as
  `detection_calibrated`; test is scored at the chosen threshold, never at a test-tuned one.
- **Risk model.** The cliff-risk logistic becomes a shallow capped gradient-boosted classifier
  (`max_iter=200, learning_rate=0.05, max_depth=3`) over three added features (history spread,
  recent-vs-older delta, race phase), isotonic-calibrated on validation, with its decision
  threshold chosen on validation by F1.
- Two alternative detectors were evaluated and rejected on measurement: conformal wear-band
  exceedance (two consecutive laps beyond q95) and thresholded GBM risk.

## Consequences

Frozen 2023–25 test split: conformal coverage 81.2% / 95.3% against the bootstrap band's
73.9% / 86.1% — nominal coverage restored, mildly conservative at 80%. Seed spread of the
bagged point prediction is ≤ 0.0024 s MAE across horizons, and bagging moves h5–15 pooled MAE
by 0.0001 s: the point estimate was already stable; bagging is evidence, not accuracy.
Detection under one consistent label set (persistent onset within five laps, 261 test positives):
validation-calibrated thresholds improve seven of eight forecasters over the fixed 1.0 s rule
(best F1 0.140, torch_gru, versus 0.038 fixed) but plateau at 0.14; conformal exceedance scores
0.032 and is rejected; thresholded GBM risk scores 0.093. On the untouched 2026 exam calibrated
thresholds reach F1 0.150–0.191 — the same plateau, higher base rate. The risk model improves
where it matters: AUC 0.563 → 0.685 frozen and 0.465 → 0.650 on the exam, so cliffs can now be
ranked and triaged even though thresholded detection remains unsolved (D grade stands).
h5–15 pooled MAE: wear 0.918 vs last value 0.907 — the wear model still loses on accuracy;
its contribution is calibrated uncertainty, not a better point forecast.
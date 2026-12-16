# Audit · Conformal wear intervals, multi-seed bagging and detection calibration

- Date: 2026-12-16 · Phase: measurement-review follow-up; [ADR 0014](../decisions/0014-conformal-wear-intervals-and-detection-calibration.md)
- Code: commit after `db454ff518`; the wear pipeline gained seeds, bagged points, conformal
  quantiles and a conformal detector; the comparison pipeline gained validation-calibrated
  detection thresholds; the cliff-risk model became a capped GBM with three added features.
- Commands:

```
.venv/Scripts/python.exe -m tyrecliff wear --bootstraps 20 --output artifacts/wear.json
.venv/Scripts/python.exe -m tyrecliff wear --dataset data/processed/dataset-2026-exam.json --bootstraps 20 --output artifacts/exam/wear.json
.venv/Scripts/python.exe -m tyrecliff compare --target-mode delta --baselines artifacts/baselines-delta.json --scratch artifacts/recurrent-delta.json --output artifacts/comparison-delta.json
.venv/Scripts/python.exe -m tyrecliff compare --baselines artifacts/baselines.json --scratch artifacts/recurrent.json --output artifacts/comparison.json
.venv/Scripts/python.exe -m tyrecliff compare --dataset data/processed/dataset-2026-exam.json --target-mode delta --baselines artifacts/exam/baselines-delta.json --scratch artifacts/exam/recurrent-delta.json --output artifacts/exam/comparison-delta.json
.venv/Scripts/python.exe -m tyrecliff compare --dataset data/processed/dataset-2026-exam.json --baselines artifacts/exam/baselines.json --scratch artifacts/exam/recurrent.json --output artifacts/exam/comparison-ensemble.json
.venv/Scripts/python.exe -m tyrecliff cliff-probability --output artifacts/cliff-probability.json --plot reports/assets/cliff-reliability-2025.png
.venv/Scripts/python.exe -m tyrecliff cliff-probability --dataset data/processed/dataset-2026-exam.json --output artifacts/exam/cliff-probability.json --plot reports/assets/cliff-reliability-2026.png
```

## Wear intervals and seeds (20 seeds × 3 seeds, horizons 15)

| Split | Band 80 / 95 | Conformal 80 / 95 | Nominal |
| --- | --- | --- | --- |
| frozen validation | 0.722 / 0.852 | calibration set | — |
| frozen test | 0.739 / 0.861 | 0.812 / 0.953 | 0.80 / 0.95 |
| exam validation | 0.759 / 0.874 | calibration set | — |
| exam test | 0.693 / 0.821 | 0.736 / 0.916 | 0.80 / 0.95 |

Per-seed bagged MAE spread: ≤ 0.0024 s frozen, ≤ 0.0009 s exam (h1–h15). Bagging vs single
fit, h5–15 pooled test MAE: frozen 0.9176 vs 0.9177; exam 1.1167 vs 1.1177. Last value pooled:
frozen 0.9068; exam 1.1212. The conformal band is the reported interval; the bootstrap band is
kept in the artifact for comparison only.

## Detection under one label set

Persistent onset within five laps (`cliff.cliff_label`): 261 frozen test positives, 388 exam
test positives. Thresholds for forecasters chosen on validation by F1 over
{0.5, 0.75, 1.0, 1.25, 1.5, 2.0} s; conformal detector = two consecutive laps beyond q95;
risk detector = GBM probability at its validation F1 threshold.

| Detector | Frozen matched / missed / FA | Frozen F1 | Exam matched / missed / FA | Exam F1 |
| --- | --- | ---: | --- | ---: |
| Fixed 1.0 s, best forecaster (linear trend) | 62 / 199 / 709 | 0.120 | 97 / 291 / 783 | 0.153 |
| Calibrated threshold, best forecaster (torch_gru) | 46 / 215 / 349 | 0.140 | 99 / 289 / 551 | 0.191 |
| Conformal wear-band exceedance | 6 / 255 / 108 | 0.032 | 14 / 374 / 242 | 0.044 |
| Thresholded GBM cliff risk | 48 / 213 / 722 | 0.093 | 108 / 280 / 1,165 | 0.130 |

Calibration improves seven of eight forecasters over the fixed rule on identical labels
(torch_gru 0.038 → 0.122 frozen; temporal_transformer 0.014 → 0.119) but the frontier plateaus
at F1 0.19 even on the exam's higher base rate. The conformal detector is rejected: the q95 band
widens with horizon until genuine cliffs stop crossing it.

## Cliff-risk model (GBM, isotonic on validation)

| Split | n | Positives | AUC logistic → GBM | Brier (GBM cal) | Base-rate Brier | F1 at threshold |
| --- | ---: | ---: | --- | --- | ---: | ---: |
| frozen test | 11,802 | 261 | 0.570 → 0.685 | 0.0214 | 0.0216 | 0.093 |
| exam test | 8,744 | 388 | 0.465 → 0.650 | 0.0423 | 0.0424 | 0.133 |

Ranking is now usable on both splits; absolute probabilities remain base-rate close, so the
improvement is triage ordering, not calibrated magnitude.

## Reading

- Conformal intervals fix the frozen-split undercoverage and improve the exam split without
  reaching nominal: exchangeability fails across the regulation change, which is exactly what
  split-conformal is allowed to reveal and not allowed to hide.
- Bagging is stability evidence, not accuracy: the point fit was already seed-stable.
- Detection remains a plateau (F1 ≤ 0.19) under every formulation tried; the grade on cliff
  detection stays D, and the risk model's D+ becomes a C- on ranking with calibrated magnitude
  still absent.
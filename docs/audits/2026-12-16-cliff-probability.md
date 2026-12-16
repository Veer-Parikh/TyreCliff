# Audit · Calibrated cliff probability

- Date: 2026-12-16 · Phase: [phase 7 step 2](../plans/phases/phase-7-wear-and-report-card.md),
  protocol in [ADR 0012](../decisions/0012-calibrated-cliff-probability.md)
- Code: commit after `f9ce94d`; the only source changes are the new component
  (`models/cliff.py`, `pipeline/cliff_probability.py`, CLI subcommand) and its tests. No
  existing pipeline, threshold or split rule was touched.
- Commands:

```
.venv/Scripts/python.exe -m tyrecliff cliff-probability --plot artifacts/cliff-probability.png
.venv/Scripts/python.exe -m tyrecliff cliff-probability --dataset data/processed/dataset-2026-exam.json --output artifacts/exam/cliff-probability.json --plot artifacts/exam/cliff-probability.png
```

## Protocol

Label per prepared window: persistent cliff onset within the next five laps (two-lap 1.0 s rule
from `cliff_onset`, then no lap within five of the onset at or below the pre-cliff median +
0.5 s, the recovery-audit rule); 0 without onset; excluded when censored or follow-up empty.
Ten cutoff-time features (history slope, last-lap deviation, tyre age, laps remaining, mean
history track temperature, cutoff lap, compound one-hot), standardised on train. Logistic
regression (scikit-learn, regularisation 1.0) on the train split; isotonic calibration fit on
the validation split only; test scored raw and calibrated, never fitted.

| Dataset | Labeled windows | Positives | Train / val / test |
| --- | ---: | ---: | --- |
| frozen 2023–25 | 33,296 | 690 | 9,623 / 11,871 / 11,802 |
| exam 2023–26 | 42,040 | 1,078 | 21,494 / 11,802 / 8,744 |

## Measurements

| Split | n | Positives | Base rate | AUC raw → cal | Brier raw → cal | Log loss raw → cal | Base-rate Brier |
| --- | ---: | ---: | ---: | --- | --- | --- | ---: |
| frozen validation | 11,871 | 233 | 1.96% | 0.664 → 0.677 | 0.0215 → 0.0190 | 0.108 → 0.092 | 0.0192 |
| frozen test (2025) | 11,802 | 261 | 2.21% | 0.563 → 0.570 | 0.0223 → 0.0216 | 0.112 → 0.108 | 0.0216 |
| exam validation | 11,802 | 261 | 2.21% | 0.479 → 0.559 | 0.0218 → 0.0215 | 0.109 → 0.104 | 0.0216 |
| exam test (2026) | 8,744 | 388 | 4.44% | 0.442 → 0.465 | 0.0447 → 0.0435 | 0.211 → 0.206 | 0.0424 |

Reliability on the test splits collapses onto the base rate. Frozen 2025: one populated bin,
predicted 0.0213 vs observed 0.0221. Exam 2026: 8,556 windows in [0, 0.1) predicted 0.0294 vs
observed 0.0453, and 188 windows in [0.1, 0.2) predicted 0.142 with zero observed positives —
the only bin above the base rate is empty of cliffs. No window anywhere in either dataset is
assigned probability ≥ 0.5, so precision and recall at the 0.5 threshold are undefined/zero.
Diagrams: `reports/assets/cliff-reliability-2025.png` and `-2026.png`.

## Reading

- Isotonic calibration does its mechanical job: log loss improves on every test split it sees.
- The signal is not there. Discrimination is weak on 2025 (AUC 0.57), below chance on the
  untouched 2026 (0.44 → 0.47 after calibration), and the 2026 calibrated Brier (0.0435) is
  worse than the base-rate predictor (0.0424). Validation AUC even flips direction between the
  two fits (0.66 vs 0.48), so the validation split cannot rescue the exam transfer either.
- Therefore window-level cliff risk, as labelled and featured here, is not learnable under the
  frozen protocol, and the calibrated probability reduces to the base rate. That reduction is
  the published result: the honest "30% within five laps" style statement this collection
  supports is "2–4%, and nothing at the cutoff is observable enough to move it".
- The item closes as a measured negative. Cliff-aware strategy use stays open until a label or
  feature set carries signal; fitting one now would tune against an empty metric.

## Checks

- `pytest tests/unit/test_cliff_probability.py`: 3 passed (labels across persistent/recovered/
  negative/censored stints, calibration and reliability math, deterministic pipeline artifact).
- Full suite, `ruff check`, `ruff format --check` green after the change.
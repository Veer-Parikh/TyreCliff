# Phase 5 · Sequence model comparison

- Roadmap: Week 13
- Status: Comparison, four ablations and plot generation implemented. Real-data results obtained: eight models, 725,872 paired predictions, validation curves and input gradients rendered.
- Depends on: [Phase 4](phase-4-recurrent-from-scratch.md)

## Implementation

The `compare` command trains a GRU, LSTM and one-layer temporal Transformer on the prepared training split. Each consumes the same lap-time residual history used by the scratch networks. The Transformer uses learned positions and sees only history through the observed cutoff. A linear head predicts all horizons, and the loss includes only observed targets. The default is 20 fixed epochs with Adam, width 16, and seeded minibatch order.

Re-run preparation and generate the baseline and scratch artifacts from the new dataset ID to populate track temperature. Then run:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[models,parity,plots,dev]"
.\.venv\Scripts\python.exe -m tyrecliff compare --ablations
.\.venv\Scripts\python.exe -m tyrecliff plot-comparison
```

The command writes `artifacts/comparison.json`. It checks both input artifacts against the dataset and requires one prediction per eligible held-out window and horizon from each model. Metrics include compound, horizon and exact stint length, with counts. Stint length counts all prepared rows in the driver-race-stint and serves as a retrospective reporting field. Select short and long buckets after reviewing validation coverage.

Cliff evaluation uses the Phase 2 threshold on the paired forecast prefix. The report counts observed, negative and censored windows, plus matched onsets, misses and false alarms. Onset MAE covers matched events only.

With `--ablations`, each PyTorch model runs four independent validation variants on the same windows. The variants shorten history, narrow hidden width, add the track-temperature channels, or add the fuel-proxy channel. Temperature uses the latest valid same-race reading at or before each historical lap end. Its missingness indicator lets the model distinguish train-mean imputation from an observed average. The fuel proxy is negative race lap number, which encodes elapsed race distance within a circuit in laps. It cannot identify physical fuel mass or distinguish fuel burn from other effects of race progress. Both covariate transforms fit only on training windows. The report gives temperature coverage per split and records a skip reason if training or validation has no usable temperatures. See the [feature decision](../../decisions/0004-sequence-covariates.md).

The plot command reads the saved JSON and renders `validation-curves.png` and `input-gradients.png` under `artifacts/comparison-plots/`. The gradient plot shows next-lap input sensitivity by lap offset in the longest validation stints. Use `--comparison` and `--output-dir` to render a different artifact or output location.

## Exit criteria

Publish MAE/RMSE by compound, horizon and stint length with window counts. Include ablation and gradient plots. Report cliff timing error and censoring coverage using the protocol frozen in Phase 2.

Update [current state](../../../memory/CURRENT_STATE.md) and link the verification evidence from the [audit index](../../audits/README.md).

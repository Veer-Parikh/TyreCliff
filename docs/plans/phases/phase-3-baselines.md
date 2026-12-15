# Phase 3 · Forecast baselines

- Roadmap: Week 12
- Status: Implemented. Real scores obtained on the 2023–2025 dataset: 272,202 paired predictions.
- Depends on: [Phase 2](phase-2-targets-and-splits.md)

## Implementation

Implement last value, linear regression on the observed portion of each stint and gradient boosting with lag features. Train and tune only on fold train and validation sets. Export predictions for a common set of windows and horizons.

## Exit criteria

Record reproducible MAE/RMSE by compound and horizon. Verify baseline forecasts use only pre-cutoff laps, with a fixture in which changing future times leaves the forecast unchanged.

Update [current state](../../../memory/CURRENT_STATE.md) and link the verification evidence from the [audit index](../../audits/README.md).

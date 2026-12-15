# ADR 0004 · Cutoff-safe sequence covariates

Accepted 2026-12-14 for the Phase 5 validation ablations.

Raw race snapshots provide a lap-end session time and may provide a weather stream. For each history lap, take the latest finite track temperature with a weather time at or before the lap end in the same race. A missing observation stays null in preparation. Carry-forward has no age limit. Long weather gaps can make the carried temperature stale. At model fit time, standardize using observed training history only, impute missing values to the training mean and supply a missingness indicator. Skip the temperature variant when training or validation has no observations and record coverage. This preserves the same windows across variants, including those with missing weather.

Use negative race lap number as a simple declining fuel proxy. It is available throughout the stint, survives pit stops and needs no realized race length, fuel capacity or telemetry. Standardize it on training windows only. It provides a race-progress signal whose effect may also reflect other changes over a race.

Each covariate is added independently to the residual-history reference and scored on validation only. Adding channels changes the number of input weights. Compare the curves as model variants with fixed hidden width and training budget. Prepared schema 1 remains readable and the new preparation revision changes the dataset ID to prevent accidental joins with older artifacts.

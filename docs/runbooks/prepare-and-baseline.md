# Prepare data and run baselines

After the full collection manifest is present, run from the TyreCliff project root:

```powershell
docker compose --profile analysis run --build --rm analysis prepare
docker compose --profile analysis run --rm analysis baseline
```

The build needs access to install Python dependencies. The analysis container runs offline and writes to the local data and artifacts directories. On Linux, make both directories writable by container UID 10001.

For a local environment, install with `python -m pip install -e ".[models,dev]"`, then run `python -m tyrecliff prepare` and `python -m tyrecliff baseline`. Preparation itself runs without the models extra.

- `prepare` reads `data/raw/manifest-2023-2024-2025.json`. Use `--manifest` and `--output` to override paths. The default dataset is `data/processed/dataset.json`. Review exclusion counts and split/compound/horizon coverage before scoring.
- `baseline` reads the prepared dataset. Use `--dataset` and `--output` to override paths. The default result is `artifacts/baselines.json`. Review MAE, RMSE, and window counts per split, compound, horizon, and model. The output includes the package version and prediction rows to support comparisons.

The [preparation protocol](../decisions/0003-preparation-and-baselines.md) records the initial parameters and eligibility rules.

# Data

The [collection runbook](../docs/runbooks/collect-races.md) describes how to populate this directory. FastF1's request cache is in `cache/fastf1/`. Versioned race snapshots and collection manifests are in `raw/`. Generated data is ignored by Git.

Later phases use `interim/` for cleaned tables and `processed/` for modelling windows and split manifests. Keep small synthetic fixtures in `tests/fixtures/`.

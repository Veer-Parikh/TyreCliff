# TyreCliff

TyreCliff forecasts future Formula 1 lap times and investigates whether tyre degradation cliffs can be detected early enough to inform pit-stop simulations. It will compare simple baselines and sequence models on races and seasons held out in time.

## Start here

```powershell
docker compose run --build --rm cli
docker compose --profile dev run --build --rm checks
```

The smoke command emits a JSON log and exits. Phase 0 contains the runnable scaffold. The Phase 1 collector is available. See the [race collection runbook](docs/runbooks/collect-races.md) for the pilot and three-season backfill.

- [Project documentation](docs/README.md)
- [Phase plans](docs/plans/README.md)
- [Current state](memory/CURRENT_STATE.md)
- [Assistant instructions](AGENTS.md)
- [Local development](docs/guides/development.md)

[Prepare data and evaluate baselines](docs/runbooks/prepare-and-baseline.md) after the complete race manifest is available.

The [pit-strategy notebook](notebooks/pit-strategy.ipynb) runs three synthetic races without a data backfill. It compares one-stop timing with staying out and shows how the decision changes with pit loss.

The [results report](reports/final-results.md) and [blog draft](reports/blog-draft.md) document the fixture workflow and the historical evaluation still to run.

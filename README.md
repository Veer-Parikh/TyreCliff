# TyreCliff

TyreCliff forecasts future Formula 1 lap times and investigates whether tyre degradation cliffs can be detected early enough to inform pit-stop simulations. It compares simple baselines and sequence models on races and seasons held out in time — the full 2023–2025 evaluation has run: 70 races, 50,293 windows, eight forecasters, 725,872 paired predictions.

## Start here

```powershell
docker compose run --build --rm cli
docker compose --profile dev run --build --rm checks
```

The smoke command emits a JSON log and exits. Data collection runs on the free OpenF1 API ([ADR 0006](docs/decisions/0006-openf1-data-source.md)) — see the [race collection runbook](docs/runbooks/collect-races.md); snapshot reuse makes reruns cheap.

- [Project documentation](docs/README.md)
- [Phase plans](docs/plans/README.md)
- [Current state](memory/CURRENT_STATE.md)
- [Assistant instructions](AGENTS.md)
- [Local development](docs/guides/development.md)
- [Streamlit frontend](docs/runbooks/frontend.md)

[Prepare data and evaluate baselines](docs/runbooks/prepare-and-baseline.md) on the collected manifest, then `recurrent` and `compare --ablations` for the full eight-model comparison.

The [pit-strategy notebook](notebooks/pit-strategy.ipynb) replays three held-out 2025 races under frozen assumptions and compares one-stop timing with staying out across a pit-loss grid; `fixture_mode = True` switches to the synthetic walkthrough.

The [results report](reports/final-results.md) and [blog draft](reports/blog-draft.md) document the real evaluation — last-value wins test accuracy, cliff detection splits into conservative and false-alarm-prone regimes, and strategy conclusions stay assumption-conditional. The [project summary](reports/project-summary.md) is the phase-by-phase completion record.

To browse it all interactively — a static Next.js app over the export bundle ([ADR 0008](docs/decisions/0008-static-nextjs-frontend.md)):

```powershell
.\.venv\Scripts\python.exe -m tyrecliff frontend-export   # regenerate web/public/data
cd web; npm install; npm run dev                          # http://localhost:3000
```
# Architecture

`ingest → prep → features → models → evaluation → strategy`

| Location | Responsibility |
| --- | --- |
| `core/` | Shared logging now. Add paths and configuration when pipeline stages need them. |
| `ingest/` | FastF1 adapter, cache, raw snapshots and manifests. |
| `prep/` | Lap eligibility, stint boundaries and labels. |
| `features/` | Point-in-time features and sequence windows. |
| `models/` | Baseline and recurrent/attention model implementations. |
| `evaluation/` | Chronological folds, metrics and experiments. |
| `strategy/` | Offline pit-stop simulation. |
| `pipeline/` | Coordinate stages and persist artifacts. |
| `infra/` | Docker build targets and infrastructure notes. |
| `notebooks/`, `reports/` | Exploration and published findings. |

The CLI is the entry point. Models consume prepared examples and should have no FastF1 or Docker dependencies. Later implementations should persist dataset and fold versions with every result.

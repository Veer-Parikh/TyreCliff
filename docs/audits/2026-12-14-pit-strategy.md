# 2026-12-14 · Pit strategy fixture replay

The notebook ran end to end with a local Jupyter kernel. It rendered nine scenario rows and a three-panel pit-loss sensitivity figure using three synthetic races. The recorded stop is a fixture field and its time is re-simulated under the same conditions as the selected action.

| Fixture | Recorded action | Selected at 12 s loss | Selected at 18 s loss | Selected at 24 s loss |
| --- | --- | --- | --- | --- |
| Harbour | Pit lap 18 | Pit lap 16 | Pit lap 16 | Pit lap 16 |
| Hills | Stay out | Stay out | Stay out | Stay out |
| Airport | Pit lap 23 | Pit lap 21 | Pit lap 21 | Stay out |

Unit tests hand-checked the pit cost, fresh-tyre reset, modeled distance and tie rule. A leakage test changed the recorded stop and future targets without changing the simulation, then confirmed that a history lap after the decision cutoff was rejected.

| Check | Observed result |
| --- | --- |
| `python -m tyrecliff smoke` | Passed |
| `python -m ruff check .` | Passed |
| `python -m ruff format --check .` | Existing formatting failures in baseline and ingestion. Changed files pass. |
| `python -m pytest -q` | 22 passed |
| Notebook schema validation and kernel execution | Passed, including the rendered table and PNG |

The Phase 6 real-race exit criteria and writeup are pending the backfill. The fixture outcomes are software-verification results. [Simulation assumptions](../decisions/0005-pit-strategy-replay.md)

## Report and blog draft

The report's eight next-lap metric rows were checked against the saved three-season fixture comparison. The Airport remaining-time example was recomputed using the strategy adapter, and the local links and PNG were verified. The collection directory still contains zero snapshots. The report and draft reserve historical rankings, ablation findings and strategy conclusions for the backfill. [Results report](../../reports/final-results.md) · [Blog draft](../../reports/blog-draft.md)

The documentation session reran smoke, lint and the full test suite. Smoke and lint passed, and all 22 tests passed. The repository-wide format check still flags existing formatting in baseline and ingestion.

# Phase 6 · Pit strategy and final report

- Roadmap: Week 13
- Status: Complete. Three held-out 2025 cases replayed under assumptions frozen before evaluation; notebook executed in historical mode; report and blog populated with measured results. See the [2026-12-14 strategy audit](../../audits/2026-12-14-historical-strategy.md).
- Depends on: [Phase 5](phase-5-model-comparison.md)

## Implementation

The [strategy notebook](../../../notebooks/pit-strategy.ipynb) replays three synthetic cases by default. The simulator uses the existing linear-trend forecast at a fixed lap-end cutoff and holds the last forecast beyond its horizon. It scores staying out and every future pit-in lap before the scheduled finish. The model adds pit loss once and starts fresh-tyre pace on the following lap. The replay compares the chosen action with the recorded stop under the same assumptions and varies pit loss over a scenario grid. [Simulation assumptions](../../decisions/0005-pit-strategy-replay.md)

The [results report](../../../reports/final-results.md) and [blog draft](../../../reports/blog-draft.md) use the fixtures to show the workflow. After the backfill, configure three held-out races and supply pre-cutoff or training-derived fresh-tyre pace assumptions. Switch the notebook to historical mode, then fill the report's historical sections and revise the blog using the measured metrics and replays.

## Exit criteria

Publish a rerunnable three-race notebook, results table, plot links and limitations. Explain which models win on short versus long stints using measured results.

Update [current state](../../../memory/CURRENT_STATE.md) and link the verification evidence from the [audit index](../../audits/README.md).

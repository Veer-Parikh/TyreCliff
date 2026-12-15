# ADR 0002 · Race acquisition

- Date: 2026-12-09
- Status: Partially superseded by [ADR 0006](0006-openf1-data-source.md) (source and season range). The ZIP snapshot format and coverage rules below remain in force.

Use the 2022, 2023 and 2024 main race sessions as the initial collection range. Official Formula 1 race results establish expected counts of 22, 22 and 24. This range provides three completed seasons for downstream chronological splits. Sprint, qualifying and practice sessions are outside the initial dataset.

Store a ZIP per race, with CSV tables and JSON metadata. The ZIP can be published as one atomic file and inspected with standard tooling. Preserve FastF1 column values as serialized source values. Skip full car telemetry during initial acquisition. Keep FastF1's cache separate and retain lap, weather, track-status, race-control and result tables when available.

Sources: [2022 results](https://www.formula1.com/en/results/2022/races), [2023 results](https://www.formula1.com/en/results/2023/races), [2024 results](https://www.formula1.com/en/results/2024/races).

# ADR 0006 · OpenF1 data source

- Date: 2026-12-14
- Status: Accepted. Supersedes the source and season range of [ADR 0002](0002-race-acquisition.md); the ZIP snapshot format and coverage rules of ADR 0002 remain in force.

Formula 1 moved its live-timing API behind account authentication in October 2026. FastF1 requests now return HTTP 401 without an F1TV subscription, the FastF1 mirror carries no timing data for the target races, and the 2024 Bahrain pilot failed with zero snapshots for this reason. The project has no F1TV subscription.

Collect race data from the free OpenF1 REST API through a new `OpenF1Source` adapter that implements the existing `RaceSource` protocol. The adapter synthesizes the same `laps.csv` columns the preparation stage consumes—DriverNumber, LapNumber, Time, LapTime, Stint, Compound, TyreLife, PitInTime, PitOutTime, TrackStatus—from OpenF1's stints, laps, weather and race-control endpoints, plus optional `weather_data.csv` and `race_control_messages.csv` tables. Snapshot format, eligibility rules, splits, baselines and models are unchanged. The dataset range moves from 2022–2024 to 2023–2025: three completed seasons (22, 24 and 24 races) for the chronological split. The FastF1 adapter stays available behind `--source fastf1` for accounts that hold a subscription.

Consequences:

- Per-lap TrackStatus is derived, not observed. Race-control messages form a status state machine: safety-car deployments and endings, green/clear, yellow, double yellow and red flags transition it; a lap is non-green when a caution was set during its lap window or the state at its end is non-green. Blue, chequered and driver-scope messages never change status. The vocabulary was verified against 2025 races, including safety-car and red-flag events.
- OpenF1 publishes no `IsAccurate`, `FastF1Generated` or `Deleted` equivalents, so those exclusion channels stay empty for OpenF1 snapshots.
- Round numbers are assigned by meeting date because OpenF1 exposes no round field. They are stable internal identifiers, not official F1 round numbers. The cancelled 2023 Emilia Romagna Grand Prix (May 2023 flooding) is excluded through the API cancellation flag, so 2023 contributes 22 races.
- Pit-stop marking comes from stint boundaries, not the pit endpoint, which OpenF1 does not serve for every season: the final lap of a stint carries PitInTime and the first lap of the next stint carries PitOutTime. Stints with no published laps are dropped so artifacts such as the phantom one-lap stints at Spa 2024 create no pit boundaries. Lap data is cross-checked against stint ranges: a stint ending more than three laps beyond the last published lap fails the race as a suspected truncated response. HTTP 429 throttling is retried with backoff.
- OpenF1 occasionally publishes lap records without a session timestamp, such as the first lap of the 2023 Australian Grand Prix. These records are retained with empty time fields and an unknown track status so preparation excludes them and coverage counts expose the gap.
- The free API allows 100 requests per minute. The adapter paces requests at roughly 1.4 per second; a full three-season backfill completes in minutes. Snapshot reuse on rerun is unchanged.
- Metadata and manifests record `source_version` (renamed from `fastf1_version`) so snapshots identify their provider.
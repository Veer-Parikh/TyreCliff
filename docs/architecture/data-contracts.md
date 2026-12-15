# Data contracts

The raw, prepared and baseline prediction contracts are implemented. See the [preparation runbook](../runbooks/prepare-and-baseline.md) for default paths and the [protocol](../decisions/0003-preparation-and-baselines.md) for eligibility and split rules.

Each race ZIP contains metadata with season, event round, session, date, source version, collection timestamp, schema version and coverage. The lap CSV retains FastF1-shaped columns including DriverNumber, LapNumber, LapTime, Stint, Compound, TyreLife, PitInTime, PitOutTime and TrackStatus. Race identity, driver number and lap number form the unique key. Raw durations remain in source CSV representation. Phase 2 converts them to numeric seconds where needed. Optional weather, status, race-control and results CSVs are recorded as missing when unavailable.

| Dataset | Grain and identity | Fields and invariants |
| --- | --- | --- |
| Raw race laps | Season, event round, race session, driver, lap number | Preserve source values plus event date and source version. Store lap time in seconds after normalization. |
| Prepared laps | Raw lap key plus stint ID | Keep original race lap numbers, tyre age, compound, and eligibility/exclusion reasons. Never stitch sequences across gaps created by filtering. |
| Windows | Stint identity plus cutoff lap | Inputs are available by the end of the cutoff lap. History stays within the same stint. Future targets use consecutive eligible laps in the same stint. |
| Targets | Window key plus forecast horizon | Store future lap times and eligibility. Cliff timing tracks observable events and censoring when a pit stop or race finish cuts observation short. |
| Split manifest | Versioned fold and race identity | Group all drivers and stints of a race together. Earlier seasons train, later seasons validate/test. Save membership and fit transforms only on training data. |
| Predictions | Run ID, fold ID, window key, horizon | Keep paired actuals/predictions, model and configuration identity, and dataset version for cross-model comparisons. |

Keep observed fuel data, if available, distinct from an estimated proxy. Any feature used at inference must be computable at the cutoff. Retrospective information can be used for labels, subject to split membership.

The comparison artifact joins forecasts using dataset and split IDs plus race, driver, cutoff lap and horizon. It rejects duplicate or missing prediction rows and inconsistent actuals. Exact stint length is a retrospective reporting field computed from prepared laps. Phase 5's initial sequence models consume only cutoff history residuals.

New prepared windows include nullable `history_track_temp_c` values aligned to `history_laps`. The weather join uses lap and weather session times in the same race. Each temperature comes from the latest valid sample at or before that lap's end. Older prepared artifacts remain readable and have no observed temperature history. The variant uses train-only observed-value statistics and a missingness channel. The fuel-proxy variant derives its input from negative `history_laps`.

A strategy case names one prepared window by race, driver and cutoff lap. It supplies scheduled lap count, a fresh-tyre pace scenario, and a list of pit-loss assumptions. The notebook's optional recorded-stop reference is retrospective and used only for comparison. The forecast adapter uses history through the cutoff and produces the full configured horizon independently of target availability.

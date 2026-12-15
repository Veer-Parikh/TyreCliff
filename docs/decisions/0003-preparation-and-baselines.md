# ADR 0003 · Preparation and initial baseline protocol

Status: implemented for fixtures on 2026-12-11. Revisit coverage and thresholds after live ingestion, before scoring the test season.

- Use five consecutive eligible laps ending at the cutoff, with one-, two- and three-lap-ahead targets when available. Require the same driver, stint and compound with no skipped race laps. Keep excluded laps with reasons.
- Eligible laps must have a positive duration, known tyres and clear track status. Exclude pit-in/out and explicitly inaccurate, generated or deleted rows. These historical quality flags make the first dataset suitable for retrospective analysis. Investigate when each flag is available before claiming live performance.
- A cliff proxy is the start of two adjacent future laps at least one second slower than the median of the five observed laps. With a three-lap horizon, confirmed onset can be at offsets one or two. Mark a window negative only when the full observation horizon exists and no event is confirmed. Otherwise preserve the censoring status and observed prefix. This operational label can also capture traffic, weather or other pace changes.
- Use earlier seasons for training, the penultimate season for validation, and the latest season for test. Keep whole races together. This initial split becomes 2022/2023/2024 for the planned dataset.
- Fit event-name lap-time means and driver residual means on training laps only. Use the global training mean for unseen events and zero residual for unseen drivers. Event name is an imperfect track key. Include race lap number as a race-progress feature, with no physical fuel-mass correction.
- Score last observed lap, linear regression on the five observed laps, and fixed-parameter histogram gradient boosting. Boosting uses one model per horizon, train-only compound encoding, and normalized lag and target values. Use the same eligible windows for all models. Persist paired predictions and metrics in seconds via one JSON artifact.

[FastF1 track-status codes](https://github.com/theOehrly/Fast-F1/blob/main/fastf1/_api.py)

# Audit · Position effects, clean-air windows and INTERMEDIATE identification

- Date: 2026-12-16 · Phase: closes the two phase-7 open items carried from the measurement
  review (undercut/position effects in replay; INTERMEDIATE identification under mixed
  conditions).
- Measurements below come from the collected zips (`gaps.csv` Interval and GapToLeader,
  `laps.csv` TrackStatus and Stint) and from replay sensitivity on the frozen strategy cases.

## Position and clean-air measurements

Position series derived per race-lap by ranking `GapToLeader`.

- Pit position change (lap−1 → lap+2, stint-change pits): median **+2 positions lost**,
  n = 2,807; mode 0 (545), then +1 (334), +3 (308), +2 (292), +4 (273). A pit costs roughly
  two positions, consistent with rejoining behind the car that was ahead plus one or more
  cars the pit cycle drops.
- Rejoin traffic: after a pit the gap to the car ahead is ≈ pit loss − prior gap ≈ 18–20 s,
  i.e. far beyond the 2 s dirty-air threshold, so a rejoining car is in clean air by
  construction. The simulator's `rejoin_penalty_seconds` stays 0 on every frozen case; the
  measurement says a nonzero rejoin penalty is not supported by the data.
- Effective clean-air window after a rival in our traffic pits (our gap-to-ahead < 2 s at the
  rival's pit lap): residual dirty-air laps median **1**; distribution over 888 events:
  0 laps 359, 1 lap 156, 2 laps 50, 3 laps 38, 4 laps 36, 5 laps 32, 6 laps 21, ≥8 laps 175.
  The fixed three-lap `CLEAN_AIR_WINDOW` therefore granted clean air the recorded gap series
  never showed in most events, and denied it in the 20% of events where the next car ahead
  stays close for eight or more laps.

## Changes

- `strategy/traffic.py` drops `clean_air_laps`, `rival_pits_by_race` and the window override:
  penalties come from the recorded gap series alone, which already encodes clean air after a
  rival's pit. `pipeline/strategy.py` and `pipeline/report_card.py` call the simplified
  `traffic_series`.
- Sensitivity on the three frozen cases: the penalty series changes on 0 (Spain), 1 (Imola)
  and 8 (Canada) laps, but the recommended stop is unchanged in every case at every pit loss
  (stay-out under both models, margin 0.00 s). The correction removes an unsupported
  optimism, it does not move any frozen recommendation.
- Undercut and track-position exchange with rivals remain outside a single-driver
  counterfactual; this audit supplies the measured position statistics that a multi-driver
  replay would need, and closes the item as "measured, modelled where the data supports it,
  out of scope where it does not".

## INTERMEDIATE identification

TrackStatus distribution of INTERMEDIATE laps across the collection: status 1 (clear/drying)
3,828 laps; status ≥2 (wet) 905 laps — 81% of inters laps are run on a green or drying track.

Stratified fits on the frozen train+validation seasons (two-way fixed effects, minimum 50
laps per stratum):

| Stratum | n laps | Curve at ages 5 / 15 / 25 (s) | Drift |
| --- | ---: | --- | --- |
| Wet (status ≥2) | 566 | 17.03 / 15.76 / 14.51 | negative |
| Dry (status ≤1) | 2,332 | 1.41 / 1.84 / 2.84 | positive |

The wet stratum's lap-time trend is negative: within wet stints the track evolves faster than
the tyre wears, so age cannot carry the slope. The dry stratum is physical but conflates wear
with drying-track grip evolution. A single INTERMEDIATE curve across both (the previous fit)
absorbed the ~10 s condition offset and produced the negative drift and 1.6–1.7 s bootstrap sd
recorded on 2026-12-15.

Decision: **exclude INTERMEDIATE from the wear decomposition** (`EXCLUDED_COMPOUNDS` in
`pipeline/wear.py`). Downstream consumers already degrade gracefully: the strategy replay
carries INTERMEDIATE pace flat when no curve exists, and the report card marks stops with no
usable curve ungradeable. Stratified identification is the honest future path, but it needs a
condition field in the prepared dataset (TrackStatus is not carried into laps), which would
invalidate every dataset-scoped artifact; that is a schema decision, not a tuning knob.

Effect on artifacts: wear compounds reduce to HARD/MEDIUM/SOFT; report-card counts are unchanged
(1,814 graded / 717 ungraded) because no recorded 2023–25 stop has an INTERMEDIATE decision
tyre — the exclusion removes only the unidentifiable curve; frozen-case recommendations
unchanged (none of the three cases is an INTERMEDIATE stop).

## Reading

- The clean-air window was an optimism bug with a measurable distribution; removing it is a
  correction, not a tuning change, and no frozen recommendation moves.
- INTERMEDIATE is closed as unidentifiable under mixed conditions with the stratified evidence
  above; the exclusion is documented in code and here rather than left as a silent artefact.
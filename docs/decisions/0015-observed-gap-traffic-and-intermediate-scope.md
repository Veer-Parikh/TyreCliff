# ADR 0015 · Observed-gap traffic penalties and INTERMEDIATE scope

- Date: 2026-12-16 · Status: Accepted
- Phase: closes the two phase-7 items left open by the measurement review; supersedes the
  clean-air override of [ADR 0011](0011-traffic-and-window-reporting.md) and narrows the
  compound scope of [ADR 0009](0009-wear-decomposition.md)

## Context

Two open items were carried from the measurement review: whether undercut/position effects
belong in the replay, and whether INTERMEDIATE is identifiable in the wear decomposition.
Both were measured on the collection rather than argued (audit:
[2026-12-16 position and INTERMEDIATE](../audits/2026-12-16-position-and-intermediate.md)):

1. A pit costs a median of two positions (n = 2,807 stint-change pits), and after a rival's pit
   the recorded gap-to-ahead shows clean air within a median of one lap; 20% of 888 pit events
   stay dirty eight or more laps. The fixed three-lap `CLEAN_AIR_WINDOW` granted clean air the
   gap series never showed in most events and denied it in the tail. Rejoining cars are in clean
   air by construction (post-pit gaps ≈ 18–20 s), so `rejoin_penalty_seconds` stays 0.
2. INTERMEDIATE laps split 81% green/drying vs 19% wet. Stratified fixed-effects fits give the
   wet stratum a negative age drift (17.0 → 14.5 s over ages 5 → 25, track evolution dominates)
   and the dry stratum a physical but grip-confounded drift (1.4 → 2.8 s). No single curve over
   both is identifiable; the previous pooled fit absorbed a ~10 s condition offset.

## Decision

- **Observed-gap traffic.** `strategy/traffic.py` drops the clean-air override and computes
  penalties from the recorded gap series alone, which already encodes clean air after a rival's
  pit. Position exchange with rivals stays outside the single-driver counterfactual; the
  measured position statistics above are the evidence a multi-driver replay would build on.
- **INTERMEDIATE excluded from the wear decomposition.** `EXCLUDED_COMPOUNDS` in
  `pipeline/wear.py` removes it from the fit, the intervals and the report card; strategy
  replays carry INTERMEDIATE pace flat. Condition-stratified identification needs a TrackStatus
  field in the prepared dataset, which is a schema change invalidating every dataset-scoped
  artifact, and is left open rather than approximated.
- **Basis-row cache.** `models/wear.py` caches scalar hinge rows: the evaluation path asked for
  the same bounded integer ages millions of times and rebuilding the basis dominated runtime
  (4m34s → 1m24s on the 2-bootstrap diagnostic, bit-identical output).

## Consequences

- Sensitivity on the three frozen cases: the penalty series changes on 0 (Spain), 1 (Imola) and
  8 (Canada) laps; the recommended stop is unchanged in every case at every pit loss.
- Wear compounds reduce to HARD/MEDIUM/SOFT; report-card stops without a usable curve are
  ungradeable (coverage delta recorded in the changelog).
- INTERMEDIATE identification under mixed conditions moves from "open, to be tuned" to
  "open, blocked on a schema decision".
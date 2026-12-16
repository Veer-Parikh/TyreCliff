# ADR 0011 · Traffic penalties, clean air and stop-window reporting

- Date: 2026-12-15 · Status: Accepted; the clean-air window is superseded by
  [ADR 0015](0015-observed-gap-traffic-and-intermediate-scope.md)
- Phase: [phase 7 step 3](../plans/phases/phase-7-wear-and-report-card.md), follow-up to [ADR 0010](0010-pit-wall-report-card.md)

## Context

The one-stop simulator carried old-tyre pace flat and ignored traffic. The wear fit already
measured dirty-air penalties from the collected OpenF1 gap series (+0.134 s under 2 s to the
car ahead, +0.188 s under 1 s). The review asked that replays pick sensible stop windows
instead of the first feasible lap, and that break-even be computed against measured rather
than assumed fresh-tyre gain.

## Decision

- `strategy/traffic.py` builds per-lap penalty series from each race zip's `gaps.csv`
  (`Interval` column): additive dirty-air coefficients taken from `wear.json`
  `weights.traffic`. Laps without gap data carry zero.
- Clean air: when a rival inside our traffic (our interval under 2 s at their pit lap) pits,
  the penalty is zeroed for the following three laps — we emerge ahead of the pitting rival.
  This is the representable rival-pit effect; the positional undercut (gaining track position
  on a rival still on old tyres) is out of scope for a single-driver time counterfactual and
  stays out.
- The simulator takes `traffic_seconds` (applied to every remaining lap of both branches),
  `rejoin_penalty_seconds` and `rejoin_window` (charged to stop branches after the stop,
  default off). The TypeScript port mirrors both and parity fixtures cover eight scenarios,
  including traffic and rejoin, at 1e-9.
- Old-tyre carry-forward degrades at the wear-curve secant slope over the decision tyre age
  (span five laps, capped at knot 40), clipped at zero, in `replay_case` and in the report
  card. The flat carry is gone; an explicit case-file value still wins.
- The report card reports, per stop, `best_window` (contiguous stop laps within 0.5 s of the
  best-stop total) and `breakeven_pit_loss_s` (stay-out minus the best stop's loss-free
  total: the pit loss at which pitting ties staying out). The pit wall shows both.
- The playground keeps no traffic: the exported sidecar bundle carries no gap series, so the
  browser replay cannot compute penalties. Documented limitation.

## Consequences

- Interior stop windows appear: 771 of 1,308 stop-recommended grades pick a non-first-
  feasible stop, median window five laps.
- Break-even makes the assumption explicit: median break-even 49.5 s against the 20–26 s grid
  where stopping is recommended; 28% of graded stops never pay at grid losses.
- The three frozen 2025 cases recommend stay-out (break-even 17.4 / −6.1 / 8.5 s). The
  recorded calls were positional; the model says so instead of manufacturing a window.
- Optimal-call share moves 0.7% → 2.2% and median time lost 5.7 s → 1.8 s; the new
  report-card artifact supersedes the previous one.
- Undercut and position effects remain open phase-7 work.
# ADR 0005 · Fixed-cutoff pit strategy replay

Accepted 2026-12-14 for the initial Phase 6 simulator.

Compare remaining race time for a single driver over a scheduled distance known at the cutoff. Consider staying out and one stop from the following lap through the penultimate lap. Use cutoff-only linear-baseline forecasts for current tyres and carry the last prediction through the remaining laps. The simulator accepts an independent pace scenario for a fresh set, with a first-lap time and a nonnegative linear degradation rate. The pit-in lap retains the current-tyre pace and pays a fixed pit loss. The following lap uses the fresh-set first-lap pace.

The forecast adapter runs the baseline over the entire configured horizon regardless of which retrospective targets exist in preparation. Outcome-based forecast masks would otherwise make the simulator's forecast length depend on an actual stop or the end of an observable stint. The recorded stop is supplied separately for evaluation. Both the selected and recorded strategies are evaluated under the same counterfactual model.

The replay omits traffic, competing cars, weather and safety-car effects, compound and tyre allocation rules, multiple future stops and changes to scheduled distance. Uniform pit loss changes the pit-versus-stay break-even point while preserving the ranking among stops. Freeze case assumptions before using held-out outcomes to assess the replay. The initial fixture setup does not calibrate pit loss or fresh-tyre pace on real races.

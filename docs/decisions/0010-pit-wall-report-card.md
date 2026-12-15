# ADR 0010 · Pit-wall report card grading protocol

Accepted 2026-12-15 for step 4 of the external review plan.

The review's step 4 asks for the project's most distinctive output: grade every real stop in the
collection and make the report card the site's main page. The grade answers one question per
stopover: standing at a decision cutoff with only the observed history, does the recorded call
beat staying out and the best one-stop window?

Decision: grade every `pit_in` lap in the collection at the first eligible cutoff three laps
before it (four or five if the three-lap window is missing). The replay is the ADR 0005
one-stop counterfactual with measured assumptions: fresh-tyre gain per season from the
difference-in-differences audit (1.29 / 1.42 / 1.30 s for 2023–2025), fresh degradation as the
wear-curve slope from age 5 to 30 in the fitted two-way fixed-effects wear model (≈0.044 s/lap),
the frozen pit-loss grid {20, 23, 26} s with the verdict at the middle loss, the pre-registered
linear forecaster, and old-tyre pace carried flat because the measured worn-tyre slope is ≈0.
Stops on compounds without a usable wear curve (scarce compounds, unphysical slopes such as
INTERMEDIATE's selection artefact) and stops too early for a window are counted ungraded rather
than graded with fabricated assumptions.

Each grade records the stay-out and best-stop totals, the recorded plan's total, the time lost
versus the best window, the stay-out margin with a decisiveness band (toss-up <0.5 s, close
<2 s, clear beyond), and whether the recorded call was optimal at each pit loss. The site shows
the time lost with flag-coloured verdicts (optimal call, on the money ≤0.5 s, close ≤5 s, time
lost beyond), sorted worst-first per race, and states the assumptions on the page.

A grade is conditional on the one-stop remaining-time model: it ignores undercuts, track
position and neutralizations, which is why the optimal-call share is near zero and why the page
says so. The model's job here is to make the disagreement visible and measurable, not to overrule
the strategist.
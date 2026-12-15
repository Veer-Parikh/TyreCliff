# 2026-12-14 · Historical pit-strategy replays

Phase 6 on real data. Three held-out 2025 cases were frozen in `artifacts/pit-strategy-cases.json` before any replay, the notebook was switched to historical mode and executed with nbclient, and the results report and blog draft were populated from `artifacts/comparison.json` and the replay outputs.

Selection used structural rules only: test split, 12–30 laps remaining, tyre age 6–15 at the cutoff, exactly one true stop remaining (a stop is the end of any stint except the driver's last — the first selection pass wrongly counted race finishes and would have crashed `plan_for`), and a 10-second history-span sanity band. The band exists because OpenF1's flag feed misses cautions: an Imola 2025 safety-car lap (110.01 s) passed as green and drove the linear adapter to project 58-second laps for 25 laps; Spa 2024's red flag is absent from the feed entirely.

Fresh-tyre assumptions were derived from 2023 training data and then frozen. The fresh-step advantage (stint positions 1–3 vs 8–15 residuals) measured 0.000 s for every compound because fuel burn-off and traffic mask the tyre effect, so the anchor fell back to the driver's last eligible pre-cutoff lap. Degradation uses the 75th percentile of within-stint drift (median drift is negative for the same reason). The pit-loss grid [20, 23, 26] s brackets the 23 s median of 220 OpenF1 2024 pit durations sampled live.

Results: staying out wins all three cases at every grid loss under the frozen ADR 0005 linear adapter (gains over the recorded stop +18.0–24.0, +163.1–169.1 and +34.6–40.6 s). A last-value forecaster keeps the verdict but shrinks the Imola margin to +26.7–32.7 s, isolating the adapter's over-extrapolation. Break-even scanning shows any stop needs a fresh first lap about 1.0–1.4 s faster than the anchor at a 23 s loss — an advantage the training data could not substantiate. Two of the three drivers retired before the scheduled distance; the counterfactual replay still runs to it, per ADR 0005.

| Check | Observed result |
| --- | --- |
| Case freeze precedes replay | Cases written before any `replay_case` call on them |
| Notebook historical run | Executed via nbclient; table and sensitivity figure generated |
| `plan_for(recorded stop)` | In range for all three cases |
| Break-even scan | 79.63 / 78.65 / 73.73 s at 23 s loss |

Remaining verification: none for Phase 6. The strategy conclusions remain conditional on the frozen scenario assumptions; the replay omits undercuts, degradation acceleration beyond the horizon, traffic and neutralizations.
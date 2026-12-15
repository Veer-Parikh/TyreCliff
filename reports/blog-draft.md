# When is a fresh set of tyres worth the pit stop?

*Revised 2026-12-14 with real results: 70 races from 2023–2025, eight forecasters, three historical pit replays.*

A driver's last few laps are getting slower. Pitting might restore pace, but there has to be enough race left to earn back the time lost in the pit lane. I built TyreCliff to explore that decision in two steps. First, forecast the next few laps using only what was visible when the driver finished the current lap. Then ask what that forecast implies for a one-stop strategy under a specified pit loss and fresh-tyre pace.

Getting the data was itself a story: Formula 1 moved its timing API behind an F1TV subscription in October 2026, so the original FastF1 collector died with HTTP 401s. The project pivoted to the free OpenF1 API and collected 70 races (22 in 2023, 24 each in 2024 and 2025) with zero failures. [Source decision](../docs/decisions/0006-openf1-data-source.md)

## Forecast from the decision lap

The input window contains five consecutive eligible laps on the same stint. Pit-in and pit-out laps and laps without clear track status are excluded, and a window cannot cross a gap left by filtering. The target is the lap time one, two or three laps ahead. TyreCliff keeps track of which targets were observable and compares eight models on the same 45,098 held-out test windows: a last-value baseline, a linear trend, gradient boosting, a NumPy RNN and LSTM written from scratch (the LSTM verified against PyTorch with matched weights and gradients), and PyTorch GRU, LSTM and temporal Transformer.

The result is a classic mean-reversion lesson. **Last value — "the next lap looks like this lap" — wins on MAE (0.44 s) and test RMSE (1.07 s)**, ahead of every learner. The PyTorch LSTM owns the validation RMSE (1.12 s) but doesn't hold the edge on test. Linear trend is worst by a mile (test RMSE 5.08 s): extrapolating a five-lap slope amplifies noise. The gradient diagnostics explain why the simple model wins — 80–90% of the next-lap sensitivity sits on the most recent lap for every sequence model. They spend capacity re-learning what one number already provides.

Cliff detection splits the field into two regimes. The PyTorch models are conservative: ~180 false alarms against 448 real cliff events, accurate onsets (~0.13 laps) but low recall. The trend-extrapolators fire constantly — the scratch LSTM raises 1,924 false alarms, because predicted continued degradation crosses the threshold on stable stints. Nobody escapes with low miss rates: finding a 1.0 s slowdown three laps ahead is genuinely hard. [Results report](final-results.md)

## A decision that flips when pit loss rises

The simulator compares staying out with pitting on every eligible remaining lap. It starts from the pre-registered linear forecast, carries the final estimate beyond the horizon, charges pit loss once, and starts the lap after pit entry at an assumed fresh-tyre pace. Three fixture races show the mechanics: Airport flips from stop to stay-out as pit loss rises from 18 to 24 s, Harbour stays on stop, Hills stays out. [Runnable notebook](../notebooks/pit-strategy.ipynb)

![Synthetic pit-loss sensitivity for the Harbour, Hills and Airport fixtures](assets/fixture-pit-strategy-sensitivity.png)

The historical replays are less tidy. Three held-out 2025 cases — Spain, driver 12 at lap 36 of 66; Imola, driver 4 at lap 35 of 63; and Canada, driver 4 at lap 40 of 70 — with a pit-loss grid of 20/23/26 s bracketing the 23 s median of 220 measured 2024 pit-lane durations: **staying out wins every case at every loss**. Two caveats keep this honest. First, the forecaster matters more than the pit loss: swapping in a last-value forecaster keeps the verdict but collapses the Imola margin from +163 s to +27 s — the frozen linear adapter extrapolated one caution-era 110 s lap into a 25-lap fantasy of 58-second laps. Second, the recorded stops only become optimal if fresh tyres are ~1.0–1.4 s faster per lap than the driver's current pace — an advantage the 2023 training data could not substantiate (fuel burn-off and traffic mask it). Within this model, those pit stops weren't explained by pit-versus-stay timing; undercuts, degradation spikes and track position live outside the replay. [Replay assumptions](../docs/decisions/0005-pit-strategy-replay.md)

## What the evaluation answered

Races stayed intact in chronological folds (2023 train, 2024 validation, 2025 test), pace normalization fit on training only, and every model scored on identical windows. Sequence models did not beat the simple baseline on the held-out season; their advantage appeared only on validation RMSE and disappeared on test. History length and model width both measurably helped; the lap-number fuel proxy measurably hurt; track temperature helped the Transformer and hurt the recurrent models. Short stints are harder for everything (last value: RMSE 1.22 s vs 0.92 s on long stints), and errors grow with every horizon.

The honest conclusion: on this data, a five-lap window and a copied lap time go a long way, the interesting models earn their keep on tail behaviour (false-alarm control) rather than mean error, and pit-strategy conclusions live or die by assumptions the data can't settle — which is exactly why the replay freezes them before looking at outcomes. [Collection audit](../docs/audits/2026-12-14-openf1-collection.md) · [Strategy audit](../docs/audits/2026-12-14-historical-strategy.md)
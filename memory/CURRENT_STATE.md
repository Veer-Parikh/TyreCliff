# Current state · 2026-12-16

The project is complete on real data and now has an interactive frontend. Phase 1 collected 70 races (2023–2025: 22, 24, 24; 77,373 laps) from the free OpenF1 API after Formula 1's October 2026 authentication change (ADR 0006), with zero failures. Preparation produced 50,293 windows; baselines, scratch recurrent training and the eight-model comparison scored 725,872 paired predictions with validation-curve and gradient plots. Phase 6 froze three held-out 2025 strategy cases before any replay, executed the notebook in historical mode, and populated the [results report](../reports/final-results.md) and [blog draft](../reports/blog-draft.md). Trained weights persist as reloadable artifacts (`comparison-weights.pt`, `recurrent-weights.npz`) and ablation tables average three seeds; the 2026 season (23 races) was collected and run through the frozen pipeline as the final exam — a measured loss under the pre-delta protocol, but a win for the sequence models (0.067–0.080 s MAE over last value, paired CIs excluding zero) under the delta protocol of ADR 0013.

A static Next.js frontend (ADR 0008, `web/`) presents the evaluation over a committed 28MB export bundle produced by `python -m tyrecliff frontend-export`: a story narrative, race explorer, results dashboard, strategy lab with live one-stop replay (TypeScript simulator port verified against Python at 1e-9 parity) and a prediction browser. All routes prerender static; no backend. The ADR 0007 Streamlit app was removed once the static frontend covered its routes; its ADR remains as the record. See the [frontend runbook](../docs/runbooks/frontend.md).

Headline findings, corrected 2026-12-15 after an external review: recency dominance is real (80–90% of next-lap sensitivity on the most recent lap). "Last value wins" was an artefact of the absolute-pace framing: under delta framing with validation-selected epochs and three-seed ensembles (ADR 0013) all three sequence models beat it on the frozen test split with paired CIs excluding zero (transformer MAE 0.421 vs 0.441), while absolute framing stays significantly worse. 219 of 448 labelled cliffs recover on the same tyres within five laps, so detection is re-scored on 229 persistent events and every model misses more than it matches. The frozen replay's 0.0 s fresh-tyre gain is superseded by a measured ~1.3 s difference-in-differences gain: Spain flips to pitting at every loss, Canada under last value, Imola stays out. Stop laps ranked earliest-first under the flat old-tyre carry; the ADR 0011 curve-slope carry plus traffic penalties restores interior stop windows. Phase 7 (wear curve, traffic, report card, 2026 exam, calibrated cliff risk) is complete; what remains open is listed in its plan.

Step 2 (wear decomposition, ADR 0009) is built, measured and rebuilt once: the first pooled
design tied last value at 5–15 laps but its curves were confounded; the identification rebuild
(two-way fixed effects, warm-up penalties, dirty-air nuisance columns from collected OpenF1 gap
data, fuel slope from cell effects) produced monotone physical curves and the same tie — test
MAE 0.952 s vs 0.946 s for last value (7 of 11 horizons), RMSE worse at every horizon — so
carries the curves, intervals and diagnosis; step 3 (gaps, traffic, old-tyre degradation) is
recorded in the [step-3 audit](../docs/audits/2026-12-15-step3-traffic.md) and closed on
2026-12-16 by the position measurements and the observed-gap traffic model
([ADR 0015](../docs/decisions/0015-observed-gap-traffic-and-intermediate-scope.md)): the
clean-air override is gone and undercut/position exchange stays outside the single-driver
counterfactual with the measured statistics on record.


Step 4 (pit-wall report card) is complete and is now the site home: `tyrecliff report-card`
grades 1,814 of 2,531 recorded stops at a decision cutoff three laps before each call under
[ADR 0010](../docs/decisions/0010-pit-wall-report-card.md). After the step-3 second pass
([ADR 0011](../docs/decisions/0011-traffic-and-window-reporting.md), amended by
[ADR 0015](../docs/decisions/0015-observed-gap-traffic-and-intermediate-scope.md): per-lap
traffic penalties from collected gaps, curve-slope old-tyre carry, best-stop windows and
break-even pit loss) the optimal-call share is 2.3%, median time lost 1.76 s, and 771 of 1,308
stop-recommended grades pick an interior stop (median window 5 laps). The three frozen cases
recommend stay-out (break-even 17.4 / −6.1 / 8.5 s against the 20–26 s grid): their recorded
calls were positional. The 2026 final exam (phase 7 step 5) then ran under frozen commit
`60e8368`: 23 races collected once (the frozen schedule excludes the two April meetings marked
cancelled), and the result published as measured — last value wins every horizon on the
untouched season, cliff detection still misses more than it matches, and the wear band that tied
at h5–15 on 2025 wins narrowly on 2026 ([exam audit](../docs/audits/2026-12-16-2026-exam.md)).
The cliff-risk model is now a shallow capped GBM: AUC 0.685 on 2025 and 0.650 on the untouched
2026 (from 0.570/0.465 under the logistic), so cliffs can be ranked and triaged, though absolute
probabilities stay base-rate close and thresholded detection plateaus at F1 ≤ 0.19 under every
detector tried ([ADR 0014](../decisions/0014-conformal-wear-intervals-and-detection-calibration.md),
[audit](../docs/audits/2026-12-16-conformal-and-detection.md)). Conformal wear intervals
restore nominal coverage on the frozen test split (81.8%/95.4% vs 74.1%/86.6% for the band after
the INTERMEDIATE exclusion) and improve the exam split (72.8%/91.1%) without reaching nominal.
INTERMEDIATE is excluded from the decomposition as unidentifiable under mixed conditions and
undercut/position effects are closed as measured-and-out-of-scope for the single-driver
counterfactual ([ADR 0015](../docs/decisions/0015-observed-gap-traffic-and-intermediate-scope.md),
[audit](../docs/audits/2026-12-16-position-and-intermediate.md)); open after phase 7:
condition-stratified wear curves (blocked on carrying TrackStatus into the prepared dataset)
and a LICENSE file.

- [Frontend runbook](../docs/runbooks/frontend.md) · [ADR 0008](../docs/decisions/0008-static-nextjs-frontend.md)
- [Step 1 corrections audit](../docs/audits/2026-12-15-step1-corrections.md) · [Phase 7 plan](../docs/plans/phases/phase-7-wear-and-report-card.md)
- [Position and INTERMEDIATE audit](../docs/audits/2026-12-16-position-and-intermediate.md) · [ADR 0015](../docs/decisions/0015-observed-gap-traffic-and-intermediate-scope.md)
- [Historical strategy audit](../docs/audits/2026-12-14-historical-strategy.md)
- [OpenF1 adapter and collection](../docs/audits/2026-12-14-openf1-collection.md)
- [Phase 6 fixture replay verification](../docs/audits/2026-12-14-pit-strategy.md)
- [Phase 5 covariate and plot verification](../docs/audits/2026-12-14-sequence-covariates-and-plots.md)
- [Phase 5 comparison verification](../docs/audits/2026-12-14-sequence-comparison.md)
- [Phase 4 verification and collection pilot](../docs/audits/2026-12-14-recurrent-and-collection.md)
- [Latest changelog](changelog/2026-12-16.md)
# Current state · 2026-12-15

The project is complete on real data and now has an interactive frontend. Phase 1 collected 70 races (2023–2025: 22, 24, 24; 77,373 laps) from the free OpenF1 API after Formula 1's October 2026 authentication change (ADR 0006), with zero failures. Preparation produced 50,293 windows; baselines, scratch recurrent training and the eight-model comparison scored 725,872 paired predictions with validation-curve and gradient plots. Phase 6 froze three held-out 2025 strategy cases before any replay, executed the notebook in historical mode, and populated the [results report](../reports/final-results.md) and [blog draft](../reports/blog-draft.md).

A static Next.js frontend (ADR 0008, `web/`) presents the evaluation over a committed 28MB export bundle produced by `python -m tyrecliff frontend-export`: a story narrative, race explorer, results dashboard, strategy lab with live one-stop replay (TypeScript simulator port verified against Python at 1e-9 parity) and a prediction browser. All routes prerender static; no backend. The ADR 0007 Streamlit app remains until removal is confirmed. See the [frontend runbook](../docs/runbooks/frontend.md).

Headline findings: last-value wins test MAE (0.44 s) and RMSE (1.07 s) — input gradients show 80–90% of next-lap sensitivity sits on the most recent lap; the PyTorch models earn their keep as conservative cliff detectors (176–184 false alarms against 825–1,924 for trend extrapolators); the fuel-proxy ablation hurt every model; track temperature helped only the Transformer. In the frozen replays, staying out wins all three cases at every pit loss; break-even needs a ~1.0–1.4 s fresh-tyre advantage the training data could not substantiate.

- [Frontend runbook](../docs/runbooks/frontend.md) · [ADR 0008](../docs/decisions/0008-static-nextjs-frontend.md)
- [Historical strategy audit](../docs/audits/2026-12-14-historical-strategy.md)
- [OpenF1 adapter and collection](../docs/audits/2026-12-14-openf1-collection.md)
- [Phase 6 fixture replay verification](../docs/audits/2026-12-14-pit-strategy.md)
- [Phase 5 covariate and plot verification](../docs/audits/2026-12-14-sequence-covariates-and-plots.md)
- [Phase 5 comparison verification](../docs/audits/2026-12-14-sequence-comparison.md)
- [Phase 4 verification and collection pilot](../docs/audits/2026-12-14-recurrent-and-collection.md)
- [Latest changelog](changelog/2026-12-15.md)
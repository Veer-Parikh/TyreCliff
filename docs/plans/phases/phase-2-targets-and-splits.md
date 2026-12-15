# Phase 2 · Cleaning, targets and chronological splits

- Roadmap: Week 12
- Status: Implemented and fixture-verified. Ran on the full 2023–2025 dataset: 50,293 windows across 70 races with 1,241 observed cliff events.
- Depends on: [Phase 1](phase-1-data-acquisition.md)

## Implementation

Flag pit in/out laps, safety-car periods and ambiguous laps. Preserve gaps and stint boundaries. Fit driver/track normalization within each training fold and document the fuel correction assumptions. Define next-N lap windows and a cliff timing label with censoring rules. Persist race-group and season split manifests.

## Exit criteria

Fixtures exercise each exclusion and label rule. Reject windows crossing stints or gaps, future features, and overlapping race groups. Report label and horizon coverage by compound and fold.

Update [current state](../../../memory/CURRENT_STATE.md) and link the verification evidence from the [audit index](../../audits/README.md).

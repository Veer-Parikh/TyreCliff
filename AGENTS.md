# Working on TyreCliff

1. Read [current state](memory/CURRENT_STATE.md), the [spec](docs/spec/tyrecliff.md), and the relevant [phase plan](docs/plans/README.md).
2. Check [decisions](docs/decisions/README.md) and [data contracts](docs/architecture/data-contracts.md) before changing data, labels, splits, or model interfaces.
3. Put reusable logic in `src/tyrecliff`, orchestration in `pipeline`, and exploration in notebooks. Keep tests deterministic and use small local fixtures.
4. Treat the end of the observed lap as the prediction cutoff. Keep each race intact in one fold, preserve chronological order, and fit preprocessing on training data within each fold.
5. Use the standard logging interface. Run the checks documented in the development guide and record the actual outcome.
6. Update the phase plan and current state when status changes. Append a dated memory entry for each work session and record significant design decisions or verification findings in the appropriate documents.

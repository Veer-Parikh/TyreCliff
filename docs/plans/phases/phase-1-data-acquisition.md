# Phase 1 · Race data acquisition

- Roadmap: Week 12
- Status: OpenF1 collector implemented and fixture-verified (ADR 0006); the FastF1 importer remains behind `--source fastf1`. Full 2023–2025 collection completed with 70 snapshots and zero failures. See the [2026-12-14 audit](../../audits/2026-12-14-openf1-collection.md).
- Depends on: [Phase 0](phase-0-setup.md)

## Implementation

Pilot one race, record FastF1 version and requested sessions, and cache raw laps and stint metadata. Backfill at least three complete seasons using an explicit season range and a manifest. Record unavailable events and retries.

## Exit criteria

A repeat run reuses cached inputs without duplicate lap keys. Fixture coverage checks schema, cache reuse and failed sessions. Produce season/race/driver coverage counts and document gaps.

Update [current state](../../../memory/CURRENT_STATE.md) and link the verification evidence from the [audit index](../../audits/README.md).

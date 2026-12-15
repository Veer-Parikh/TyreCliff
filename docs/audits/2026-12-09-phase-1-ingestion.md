# Phase 1 verification · 2026-12-09

- Compose validated the ingestion service and existing profiles.
- Seven test functions passed under Python 3.11 using the standard-library runner. Ingestion tests exercised fixture snapshot publication, cache reuse, duplicate rejection, missing optional data, retries and reporting of partial coverage. pytest and Ruff were unavailable in this session.
- The live pilot and full backfill commands exited at startup because FastF1 was unavailable. pip could not fetch the dependency, and the shell could not resolve PyPI or the official live-timing host.
- The Docker pilot could not reach the Docker Desktop Linux engine because access to its named pipe was denied.
- Live coverage is **0 of 68 race snapshots**. FastF1 compatibility, real-race schema coverage, and the full backfill remain unverified. Run the [collection runbook](../runbooks/collect-races.md) from a network-enabled runtime to close these checks.

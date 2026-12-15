# Collect race data

The default target is the 70 main Grands Prix in 2023–2025, collected from the free OpenF1 API described in [ADR 0006](../decisions/0006-openf1-data-source.md). No account or authentication is required. Run from the project root:

```powershell
.venv\Scripts\python.exe -m tyrecliff collect --from-season 2023 --to-season 2023 --round 1
.venv\Scripts\python.exe -m tyrecliff collect --from-season 2023 --to-season 2025
```

With Docker Desktop in Linux container mode and network access:

```powershell
docker compose --profile ingest run --build --rm ingest --from-season 2023 --to-season 2023 --round 1
docker compose --profile ingest run --rm ingest --from-season 2023 --to-season 2025
```

The first pilot should log `race_collected`; a subsequent run should log `race_cached`. Completed snapshots are reused, so rerunning the same command after a partial run retries only the missing races while preserving successful snapshots. The bind mount writes artifacts to the project's `data/` directory. On Linux, the directory must be writable by UID 10001.

OpenF1 allows 100 requests per minute. The collector paces requests below that limit and retries throttling responses with backoff; a full three-season backfill takes roughly ten minutes.

Check `data/raw/manifest-2023-2024-2025.json`. Completion requires 22, 24 and 24 snapshots by season and an empty failures list. The 2023 season has 22 races because the Emilia Romagna Grand Prix was cancelled in May 2023. Review per-race driver, compound and missing-field counts and optional table gaps even when the exit code is zero.

A race snapshot is `data/raw/YYYY/round-NN-race.zip`. Round numbers are assigned by meeting date and identify races internally; they are not official F1 round numbers.

FastF1 remains available behind `--source fastf1` for accounts with an F1TV subscription. Formula 1 now requires that subscription for live timing, and the FastF1 mirror carries no data for these seasons, so OpenF1 is the default.
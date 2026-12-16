"""Recorded gap-to-ahead penalties for strategy replay and report cards."""

import csv
import io
from pathlib import Path
from typing import Mapping, Sequence
from zipfile import ZipFile

DIRTY_GAP_SECONDS = 2.0
CLOSE_GAP_SECONDS = 1.0


def gap_map(raw_dir: Path, race_id: str) -> dict:
    """(driver, lap) -> interval to the car ahead in seconds, from the race zip."""
    season, round_number = race_id.split("/")
    path = raw_dir / season / f"round-{int(round_number):02d}-race.zip"
    if not path.exists():
        return {}
    with ZipFile(path) as archive:
        if "gaps.csv" not in archive.namelist():
            return {}
        rows = csv.DictReader(io.StringIO(archive.read("gaps.csv").decode()))
        return {
            (str(int(row["DriverNumber"])), int(row["LapNumber"])): float(row["Interval"])
            for row in rows
        }


def lap_penalty(
    gaps: Mapping, driver: str, lap_number: int, coefficients: Sequence[float]
) -> float:
    """Additive dirty-air penalty for one lap; missing gap data yields zero."""
    gap = gaps.get((driver, lap_number))
    if gap is None:
        return 0.0
    dirty, close = coefficients
    return (dirty if gap < DIRTY_GAP_SECONDS else 0.0) + (close if gap < CLOSE_GAP_SECONDS else 0.0)


def traffic_series(
    gaps: Mapping,
    driver: str,
    first_lap: int,
    last_lap: int,
    coefficients: Sequence[float],
) -> tuple:
    """Per-lap dirty-air penalty over [first_lap, last_lap] from recorded gaps.

    Clean air is whatever the recorded gap series shows. After a rival ahead
    pits, the gap to the next car ahead is observed directly, so no optimistic
    window is applied: the measured residual dirty-air window after a rival pit
    is a median of one lap (40% of events clean immediately, 20% still dirty
    after eight), not the three laps the fixed window granted.
    """
    return tuple(
        lap_penalty(gaps, driver, lap, coefficients) for lap in range(first_lap, last_lap + 1)
    )

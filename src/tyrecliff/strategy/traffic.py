"""Recorded gap-to-ahead penalties and clean-air windows for strategy replay."""

import csv
import io
from pathlib import Path
from typing import Mapping, Sequence
from zipfile import ZipFile

DIRTY_GAP_SECONDS = 2.0
CLOSE_GAP_SECONDS = 1.0
CLEAN_AIR_WINDOW = 3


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


def rival_pits_by_race(laps: Sequence[dict]) -> dict:
    """Race -> lap -> drivers pitting in that lap, for clean-air detection."""
    events: dict = {}
    for lap in laps:
        if "pit_in" in lap["exclusions"]:
            events.setdefault(lap["race_id"], {}).setdefault(lap["number"], set()).add(
                lap["driver"]
            )
    return events


def clean_air_laps(
    pits: Mapping,
    driver: str,
    gaps: Mapping,
    window: int = CLEAN_AIR_WINDOW,
) -> set:
    """Laps without penalty after a rival in our traffic pits (we emerge ahead)."""
    clean = set()
    for lap, drivers in pits.items():
        if driver in drivers:
            continue
        gap = gaps.get((driver, lap))
        if gap is not None and gap < DIRTY_GAP_SECONDS:
            clean.update(range(lap + 1, lap + 1 + window))
    return clean


def traffic_series(
    gaps: Mapping,
    pits: Mapping,
    driver: str,
    first_lap: int,
    last_lap: int,
    coefficients: Sequence[float],
    window: int = CLEAN_AIR_WINDOW,
) -> tuple:
    """Per-lap dirty-air penalty over [first_lap, last_lap], zero in clean air."""
    clean = clean_air_laps(pits, driver, gaps, window)
    return tuple(
        0.0 if lap in clean else lap_penalty(gaps, driver, lap, coefficients)
        for lap in range(first_lap, last_lap + 1)
    )

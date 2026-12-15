import csv
import io
import json
import logging
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Protocol, TypeVar
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile

from tyrecliff.core.artifacts import atomic_write, json_text

logger = logging.getLogger(__name__)
T = TypeVar("T")

EXPECTED_RACES = {2022: 22, 2023: 22, 2024: 24, 2025: 24}
REQUIRED_FIELDS = {
    "DriverNumber",
    "LapNumber",
    "LapTime",
    "Stint",
    "Compound",
    "TyreLife",
    "PitInTime",
    "PitOutTime",
    "TrackStatus",
}
COVERAGE_FIELDS = ("LapTime", "Stint", "Compound", "TyreLife", "TrackStatus")
OPTIONAL_TABLES = (
    "weather_data.csv",
    "track_status.csv",
    "race_control_messages.csv",
    "results.csv",
)


@dataclass(frozen=True)
class Race:
    season: int
    round_number: int
    event: str
    date: str


class RaceSource(Protocol):
    version: str

    def schedule(self, season: int) -> list[Race]: ...

    def load(self, race: Race) -> dict[str, str]: ...


def _retry(fetch: Callable[[], T], description: str) -> T:
    for attempt in range(1, 4):
        try:
            return fetch()
        except Exception:
            if attempt == 3:
                raise
            logger.warning("source_retry target=%s attempt=%s", description, attempt, exc_info=True)
            time.sleep(2 ** (attempt - 1))
    raise AssertionError("unreachable")


def _coverage(laps: str) -> dict:
    reader = csv.DictReader(io.StringIO(laps))
    missing = REQUIRED_FIELDS.difference(reader.fieldnames or ())
    if missing:
        raise ValueError(f"Missing lap columns: {', '.join(sorted(missing))}")
    keys = set()
    drivers: Counter[str] = Counter()
    compounds: Counter[str] = Counter()
    missing_values: Counter[str] = Counter()
    for row in reader:
        driver = row["DriverNumber"]
        try:
            lap = Decimal(row["LapNumber"] or "")
        except InvalidOperation as error:
            raise ValueError(f"Invalid lap number for driver {driver}") from error
        if not driver or not lap.is_finite() or lap < 1 or lap != lap.to_integral_value():
            raise ValueError(f"Invalid lap key: {driver}, {lap}")
        key = (driver, int(lap))
        if key in keys:
            raise ValueError(f"Duplicate lap key: {key}")
        keys.add(key)
        drivers[driver] += 1
        compounds[row["Compound"] or "missing"] += 1
        for field in COVERAGE_FIELDS:
            missing_values[field] += not row[field]
    if not keys:
        raise ValueError("Session has no lap rows")
    return {
        "lap_rows": len(keys),
        "drivers": dict(sorted(drivers.items())),
        "compounds": dict(sorted(compounds.items())),
        "missing_values": dict(missing_values),
    }


def _race_snapshot(root: Path, race: Race, source: RaceSource) -> dict:
    path = root / str(race.season) / f"round-{race.round_number:02d}-race.zip"
    identity = {**asdict(race), "session": "R"}
    if path.is_file():
        try:
            with ZipFile(path) as archive:
                metadata = json.loads(archive.read("metadata.json"))
                valid = (
                    metadata["schema_version"] == 1
                    and metadata["race"] == identity
                    and metadata["source_version"] == source.version
                    and archive.testzip() is None
                    and metadata["coverage"]
                    == _coverage(archive.read("laps.csv").decode("utf-8"))
                )
                if valid:
                    return {
                        **metadata,
                        "status": "cached",
                        "path": path.relative_to(root).as_posix(),
                    }
        except (BadZipFile, KeyError, ValueError, TypeError):
            logger.warning("snapshot_invalid path=%s", path)
    tables = _retry(lambda: source.load(race), f"{race.season}/{race.round_number}")
    metadata = {
        "schema_version": 1,
        "race": identity,
        "source_version": source.version,
        "collected_at": datetime.now(UTC).isoformat(),
        "coverage": _coverage(tables["laps.csv"]),
        "missing_tables": sorted(set(OPTIONAL_TABLES).difference(tables)),
    }

    def write(destination: Path) -> None:
        with ZipFile(destination, "w", compression=ZIP_DEFLATED) as archive:
            for name, content in tables.items():
                archive.writestr(name, content)
            archive.writestr("metadata.json", json_text(metadata))

    atomic_write(path, write)
    return {**metadata, "status": "collected", "path": path.relative_to(root).as_posix()}


def collect(source: RaceSource, root: Path, seasons: list[int], race_round: int | None) -> dict:
    entries: list[dict] = []
    failures: list[dict] = []
    calendar_counts: dict[int, int] = {}
    for season in seasons:
        try:
            calendar = _retry(lambda: source.schedule(season), f"{season}/schedule")
            rounds = {race.round_number for race in calendar}
            if not rounds or len(rounds) != len(calendar):
                raise ValueError(f"Empty calendar or duplicate race rounds for {season}")
            if any(race.season != season for race in calendar):
                raise ValueError(f"Calendar contains a race outside {season}")
            calendar_counts[season] = len(calendar)
            expected = EXPECTED_RACES.get(season)
            if (
                race_round is None
                and expected is not None
                and rounds != set(range(1, expected + 1))
            ):
                failures.append(
                    {
                        "season": season,
                        "stage": "schedule",
                        "error": f"Expected rounds 1–{expected}; found {sorted(rounds)}",
                    }
                )
            if race_round is not None and race_round not in rounds:
                raise ValueError(f"Round {race_round} missing from {season} calendar")
        except Exception as error:
            logger.exception("schedule_failed season=%s", season)
            failures.append({"season": season, "stage": "schedule", "error": str(error)})
            continue
        for race in sorted(calendar, key=lambda item: item.round_number):
            if race_round is not None and race.round_number != race_round:
                continue
            try:
                result = _race_snapshot(root, race, source)
                entries.append(result)
                logger.info(
                    "race_%s season=%s round=%s lap_rows=%s",
                    result["status"],
                    season,
                    race.round_number,
                    result["coverage"]["lap_rows"],
                )
            except Exception as error:
                logger.exception("race_failed season=%s round=%s", season, race.round_number)
                failures.append(
                    {**asdict(race), "stage": "race", "error": str(error)})
    report = {
        "generated_at": datetime.now(UTC).isoformat(),
        "source_version": source.version,
        "seasons": seasons,
        "round": race_round,
        "races": entries,
        "failures": failures,
        "coverage": {
            season: {
                "calendar_races": calendar_counts.get(season, 0),
                "expected_races": EXPECTED_RACES.get(season),
                "snapshot_races": sum(row["race"]["season"] == season for row in entries),
                "lap_rows": sum(
                    row["coverage"]["lap_rows"]
                    for row in entries
                    if row["race"]["season"] == season
                ),
            }
            for season in seasons
        },
    }
    suffix = f"-round-{race_round:02d}" if race_round is not None else ""
    name = f"manifest-{'-'.join(map(str, seasons))}{suffix}.json"
    destination = root / name
    atomic_write(destination, lambda path: path.write_text(json_text(report), encoding="utf-8"))
    logger.info(
        "collection_finished snapshots=%s failures=%s manifest=%s",
        len(entries),
        len(failures),
        destination,
    )
    return report

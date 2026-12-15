import csv
import hashlib
import io
import json
import logging
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from zipfile import ZipFile

from tyrecliff.core.artifacts import atomic_write, json_text
from tyrecliff.evaluation.splits import fit_pace_offsets, pace_offset, race_id, race_splits
from tyrecliff.features.windows import CLIFF_SECONDS, HISTORY, HORIZON, build_windows
from tyrecliff.prep.laps import prepare_lap
from tyrecliff.prep.weather import temperatures_at_lap_ends

logger = logging.getLogger(__name__)


def prepare(manifest_path: Path, output_path: Path) -> dict:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest["failures"] or manifest["round"] is not None:
        raise ValueError("Preparation requires a successful full-season collection manifest")
    entries = manifest["races"]
    counts = Counter(entry["race"]["season"] for entry in entries)
    if set(counts) != set(manifest["seasons"]):
        raise ValueError("Manifest season coverage does not match its race entries")
    assignments = race_splits([entry["race"] for entry in entries])
    for season, actual in counts.items():
        expected = manifest["coverage"][str(season)]
        if actual != (expected["expected_races"] or expected["calendar_races"]):
            raise ValueError(f"Incomplete season {season}")
    windows = []
    prepared_laps = []
    training_laps = []
    provenance = {}
    exclusions: Counter[str] = Counter()
    raw_root = manifest_path.parent.resolve()
    for entry in sorted(entries, key=lambda item: race_id(item["race"])):
        race = entry["race"]
        key = race_id(race)
        track = race["event"]
        partition = assignments[key]
        path = (raw_root / entry["path"]).resolve()
        if not path.is_relative_to(raw_root):
            raise ValueError(f"Snapshot path outside collection directory for race {key}")
        snapshot = path.read_bytes()
        with ZipFile(io.BytesIO(snapshot)) as archive:
            metadata = json.loads(archive.read("metadata.json"))
            if metadata["schema_version"] != 1 or metadata["race"] != race:
                raise ValueError(f"Unexpected snapshot identity or schema for race {key}")
            raw = archive.read("laps.csv").decode("utf-8")
            weather = (
                archive.read("weather_data.csv").decode("utf-8")
                if "weather_data.csv" in archive.namelist()
                else ""
            )
        rows = list(csv.DictReader(io.StringIO(raw)))
        laps = [prepare_lap(row) for row in rows]
        temperatures = {
            (lap.driver, lap.number): temperature
            for lap, temperature in zip(laps, temperatures_at_lap_ends(rows, weather), strict=True)
        }
        if len(laps) != entry["coverage"]["lap_rows"]:
            raise ValueError(f"Unexpected lap count for race {key}")
        if len({(lap.driver, lap.number) for lap in laps}) != len(laps):
            raise ValueError(f"Duplicate lap identity in race {key}")
        provenance[key] = hashlib.sha256(snapshot).hexdigest()
        reasons: Counter[str] = Counter()
        for lap in laps:
            reasons.update(lap.exclusions)
            prepared_laps.append({"race_id": key, **asdict(lap)})
            if partition == "train" and not lap.exclusions and lap.seconds is not None:
                training_laps.append((track, lap.driver, lap.seconds))
        exclusions.update(reasons)
        race_windows = build_windows(laps)
        windows.extend(
            {
                "race_id": key,
                "track": track,
                "split": partition,
                **window,
                "history_track_temp_c": [
                    temperatures[window["driver"], number] for number in window["history_laps"]
                ],
            }
            for window in race_windows
        )
        logger.info(
            "race_prepared race_id=%s split=%s laps=%s windows=%s exclusions=%s",
            key,
            partition,
            len(laps),
            len(race_windows),
            dict(reasons),
        )
    offsets = fit_pace_offsets(training_laps)
    coverage: dict[str, dict[str, Counter]] = {}
    for window in windows:
        offset = pace_offset(offsets, window["track"], window["driver"])
        window["pace_offset"] = offset
        window["history_residuals"] = [seconds - offset for seconds in window["history_seconds"]]
        compounds = coverage.setdefault(window["split"], {})
        bucket = compounds.setdefault(window["compound"], Counter())
        bucket[f"cliff_{window['cliff_status']}"] += 1
        for horizon in range(1, len(window["target_seconds"]) + 1):
            bucket[f"horizon_{horizon}"] += 1
    dataset_id = hashlib.sha256(
        json_text([provenance, HISTORY, HORIZON, CLIFF_SECONDS, 2]).encode()
    ).hexdigest()
    result = {
        "schema_version": 1,
        "dataset_id": dataset_id,
        "split_id": hashlib.sha256(json_text(assignments).encode()).hexdigest(),
        "splits": assignments,
        "snapshot_sha256": provenance,
        "pace_offsets": offsets,
        "settings": {"history": HISTORY, "horizon": HORIZON, "cliff_seconds": CLIFF_SECONDS},
        "exclusions": exclusions,
        "coverage": coverage,
        "laps": prepared_laps,
        "windows": windows,
    }
    atomic_write(output_path, lambda path: path.write_text(json_text(result), encoding="utf-8"))
    logger.info(
        "preparation_finished races=%s windows=%s output=%s",
        len(assignments),
        len(windows),
        output_path,
    )
    return result

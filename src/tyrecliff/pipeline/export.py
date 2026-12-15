"""Export versioned frontend data sidecars from the pipeline artifacts.

The frontend consumes a static bundle, never the raw artifacts: compact
columnar JSON per race plus one metrics file, written atomically under the
output directory. Python remains the single source of truth; re-running the
export regenerates the bundle from the current dataset and comparison.
"""

import csv
import io
import json
import logging
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from zipfile import ZipFile

from tyrecliff.core.artifacts import atomic_write
from tyrecliff.prep.laps import prepare_lap
from tyrecliff.prep.weather import temperatures_at_lap_ends

logger = logging.getLogger(__name__)

SCHEMA_VERSION = 1
MODELS = (
    "last_value",
    "linear_trend",
    "gradient_boosting",
    "scratch_rnn",
    "scratch_lstm",
    "torch_gru",
    "torch_lstm",
    "temporal_transformer",
)
# Lap flag codes: eligible, pit, caution, other exclusion, missing timestamp.
FLAG_ELIGIBLE = 0
FLAG_PIT = 1
FLAG_CAUTION = 2
FLAG_OTHER = 3
FLAG_NULL_TIME = 4


def _dump(data: object) -> str:
    return json.dumps(data, separators=(",", ":"), allow_nan=False) + "\n"


def _write(output: Path, name: str, data: object) -> int:
    path = output / name
    text = _dump(data)
    atomic_write(path, lambda destination: destination.write_text(text, encoding="utf-8"))
    return len(text.encode("utf-8"))


def _manifest_path(races_root: Path) -> Path:
    candidates = sorted(
        path for path in races_root.glob("manifest-*.json") if "-round-" not in path.name
    )
    if not candidates:
        raise ValueError("No full-season collection manifest found")
    return candidates[-1]


def _flags(lap) -> int:
    if lap.seconds is None:
        return FLAG_NULL_TIME
    if "pit_in" in lap.exclusions or "pit_out" in lap.exclusions:
        return FLAG_PIT
    if "non_green_or_unknown" in lap.exclusions:
        return FLAG_CAUTION
    if lap.exclusions:
        return FLAG_OTHER
    return FLAG_ELIGIBLE


def _race_file(race_id: str) -> str:
    return race_id.replace("/", "-") + ".json"


def _race_payload(races_root: Path, entry: dict, windows: list[dict]) -> dict:
    with ZipFile(races_root / entry["path"]) as archive:
        rows = list(csv.DictReader(io.StringIO(archive.read("laps.csv").decode("utf-8"))))
        weather_text = (
            archive.read("weather_data.csv").decode("utf-8")
            if "weather_data.csv" in archive.namelist()
            else ""
        )
    laps = sorted(
        (prepare_lap(row) for row in rows), key=lambda lap: (int(lap.driver), lap.number)
    )
    temperatures = temperatures_at_lap_ends(rows, weather_text)
    ordered = sorted(
        zip(laps, temperatures, strict=True),
        key=lambda pair: (int(pair[0].driver), pair[0].number),
    )
    return {
        "laps": {
            "driver": [int(lap.driver) for lap, _ in ordered],
            "lap": [lap.number for lap, _ in ordered],
            "sec": [None if lap.seconds is None else round(lap.seconds, 2) for lap, _ in ordered],
            "comp": [lap.compound for lap, _ in ordered],
            "stint": [lap.stint for lap, _ in ordered],
            "age": [lap.tyre_age for lap, _ in ordered],
            "temp": [None if temp is None else round(temp, 1) for _, temp in ordered],
            "flags": [_flags(lap) for lap, _ in ordered],
        },
        "windows": [
            {
                "cutoff": window["cutoff_lap"],
                "driver": window["driver"],
                "comp": window["compound"],
                "age": window["tyre_age"],
                "stint": window["stint"],
                "hist": [round(value, 2) for value in window["history_seconds"]],
                "targ": [round(value, 2) for value in window["target_seconds"]],
                "cliff": window["cliff_status"],
                "onset": window["cliff_onset"],
                "off": round(window["pace_offset"], 2),
                "temp": [
                    None if value is None else round(value, 1)
                    for value in window.get("history_track_temp_c", [])
                ],
            }
            for window in windows
        ],
    }


def export(
    dataset_path: Path,
    comparison_path: Path,
    cases_path: Path,
    races_root: Path,
    output: Path,
    report_card_path: Path | None = None,
) -> dict:
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    comparison = json.loads(comparison_path.read_text(encoding="utf-8"))
    manifest = json.loads(_manifest_path(races_root).read_text(encoding="utf-8"))
    if manifest["failures"]:
        raise ValueError("Export requires a manifest without failures")
    models = sorted({row["model"] for row in comparison["predictions"]})
    if not set(models) <= set(MODELS):
        raise ValueError(f"Unexpected prediction models: {set(models) - set(MODELS)}")
    model_index = {model: index for index, model in enumerate(MODELS) if model in models}

    windows_by_race: dict[str, list[dict]] = defaultdict(list)
    for window in dataset["windows"]:
        windows_by_race[window["race_id"]].append(window)
    distances: dict[str, int] = defaultdict(int)
    for lap in dataset["laps"]:
        distances[lap["race_id"]] = max(distances[lap["race_id"]], lap["number"])
    stint_sizes: dict[str, Counter] = defaultdict(Counter)
    for lap in dataset["laps"]:
        stint_sizes[lap["race_id"]][(lap["driver"], lap["stint"])] += 1

    predictions_by_race: dict[str, list[list]] = defaultdict(list)
    for row in comparison["predictions"]:
        predictions_by_race[row["race_id"]].append(
            [
                row["cutoff_lap"],
                row["driver"],
                model_index[row["model"]],
                row["horizon"],
                round(row["predicted_seconds"], 2),
            ]
        )

    index = []
    total_bytes = 0
    file_count = 0
    for entry in sorted(
        manifest["races"],
        key=lambda item: (item["race"]["season"], item["race"]["round_number"]),
    ):
        race = entry["race"]
        race_id = f"{race['season']}/{race['round_number']}"
        race_windows = windows_by_race.get(race_id, [])
        payload = _race_payload(races_root, entry, race_windows)
        payload["id"] = race_id
        payload["event"] = race["event"]
        payload["date"] = race["date"]
        payload["split"] = dataset["splits"].get(race_id)
        payload["distance"] = distances.get(race_id, 0)
        total_bytes += _write(output, f"races/{_race_file(race_id)}", payload)
        file_count += 1
        if predictions_by_race.get(race_id):
            total_bytes += _write(
                output,
                f"predictions/{_race_file(race_id)}",
                {"race": race_id, "rows": predictions_by_race[race_id]},
            )
            file_count += 1
        index.append(
            {
                "id": race_id,
                "event": race["event"],
                "date": race["date"],
                "split": dataset["splits"].get(race_id),
                "distance": distances.get(race_id, 0),
                "laps": len(payload["laps"]["lap"]),
                "windows": len(race_windows),
                "cliffs": sum(1 for window in race_windows if window["cliff_status"] == "observed"),
                "predictions": len(predictions_by_race.get(race_id, [])),
                "stint_sizes": sorted(stint_sizes[race_id].values()),
            }
        )
        logger.info(
            "race_exported race_id=%s laps=%s windows=%s predictions=%s",
            race_id,
            len(payload["laps"]["lap"]),
            len(race_windows),
            len(predictions_by_race.get(race_id, [])),
        )

    total_bytes += _write(
        output,
        "metrics.json",
        {
            "metrics": comparison["metrics"],
            "cliffs": comparison["cliffs"],
            "curves": comparison["curves"],
            "ablation_curves": comparison["ablation_curves"],
            "input_gradients": comparison["input_gradients"],
        },
    )
    total_bytes += _write(
        output,
        "cases.json",
        json.loads(cases_path.read_text(encoding="utf-8")),
    )
    total_bytes += _write(
        output,
        "races/index.json",
        index,
    )
    file_count += 3
    report_card_summary = None
    if report_card_path is not None and report_card_path.exists():
        card = json.loads(report_card_path.read_text(encoding="utf-8"))
        total_bytes += _write(output, "report-card.json", card)
        file_count += 1
        report_card_summary = card.get("summary")
    meta = {
        "schema_version": SCHEMA_VERSION,
        "dataset_id": dataset["dataset_id"],
        "split_id": dataset["split_id"],
        "generated_at": datetime.now(UTC).isoformat(),
        "source_version": manifest["source_version"],
        "settings": dataset["settings"],
        "models": list(MODELS),
        "model_index": model_index,
        "counts": {
            "races": len(index),
            "laps": len(dataset["laps"]),
            "windows": len(dataset["windows"]),
            "predictions": len(comparison["predictions"]),
        },
        "report_card_summary": report_card_summary,
        "normalization": comparison.get("normalization"),
        "comparison_settings": comparison.get("settings"),
        "torch_version": comparison.get("torch_version"),
    }
    total_bytes += _write(output, "meta.json", meta)
    file_count += 1
    report = {
        "schema_version": SCHEMA_VERSION,
        "files": file_count,
        "bytes": total_bytes,
        "races": len(index),
        "prediction_races": sum(1 for row in index if row["predictions"]),
        "output": str(output),
    }
    logger.info(
        "frontend_export_finished files=%s bytes=%s output=%s",
        file_count,
        total_bytes,
        output,
    )
    return report
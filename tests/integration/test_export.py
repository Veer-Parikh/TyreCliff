"""The frontend export writes a versioned bundle from the pipeline artifacts."""

import json
from pathlib import Path
from zipfile import ZipFile

from tyrecliff.pipeline.export import export

LAPS_CSV = (
    "DriverNumber,LapNumber,LapTime,Stint,Compound,TyreLife,"
    "PitInTime,PitOutTime,TrackStatus,Time\n"
    "44,1,0:01:30.000,1,SOFT,1,,,1,0:01:00.000\n"
    "44,2,0:01:31.000,1,SOFT,2,0:02:30.000,,1,0:02:30.000\n"
    "44,3,0:01:30.500,2,HARD,1,,,4,0:04:00.000\n"
)
WEATHER_CSV = "Time,TrackTemp\n0:01:00.000,40.0\n0:04:00.000,41.5\n"

MANIFEST = {
    "failures": [],
    "source_version": "fixture",
    "races": [
        {
            "race": {
                "season": 2023,
                "round_number": 1,
                "event": "Race A",
                "date": "2023-03-05",
            },
            "path": "2023/round-01-race.zip",
        }
    ],
}

DATASET = {
    "dataset_id": "dataset-fixture",
    "split_id": "split-fixture",
    "splits": {"2023/1": "train"},
    "settings": {"history": 5, "horizon": 3, "cliff_seconds": 1.0},
    "laps": [
        {
            "race_id": "2023/1",
            "driver": "44",
            "number": number,
            "stint": 1 if number <= 2 else 2,
        }
        for number in (1, 2, 3)
    ],
    "windows": [
        {
            "race_id": "2023/1",
            "cutoff_lap": 2,
            "driver": "44",
            "compound": "SOFT",
            "tyre_age": 2,
            "stint": 1,
            "history_seconds": [90.0, 91.0],
            "target_seconds": [92.0],
            "cliff_status": "negative",
            "cliff_onset": None,
            "pace_offset": 90.5,
            "history_track_temp_c": [40.0, None],
        }
    ],
}

COMPARISON = {
    "metrics": [],
    "cliffs": [],
    "curves": [],
    "ablation_curves": [],
    "input_gradients": [],
    "predictions": [
        {
            "race_id": "2023/1",
            "cutoff_lap": 2,
            "driver": "44",
            "model": "last_value",
            "horizon": 1,
            "predicted_seconds": 92.3456,
        }
    ],
    "normalization": {"center": 0.0, "scale": 1.0},
    "settings": {"seed": 42},
    "torch_version": "fixture",
}


def _build(tmp_path: Path) -> tuple[Path, Path, Path]:
    races_root = tmp_path / "raw"
    zip_path = races_root / "2023" / "round-01-race.zip"
    zip_path.parent.mkdir(parents=True)
    with ZipFile(zip_path, "w") as archive:
        archive.writestr("laps.csv", LAPS_CSV)
        archive.writestr("weather_data.csv", WEATHER_CSV)
    (races_root / "manifest-2023.json").write_text(json.dumps(MANIFEST), encoding="utf-8")
    dataset_path = tmp_path / "dataset.json"
    dataset_path.write_text(json.dumps(DATASET), encoding="utf-8")
    comparison_path = tmp_path / "comparison.json"
    comparison_path.write_text(json.dumps(COMPARISON), encoding="utf-8")
    cases_path = tmp_path / "cases.json"
    cases_path.write_text(json.dumps({"cases": []}), encoding="utf-8")
    return dataset_path, comparison_path, cases_path, races_root  # type: ignore[return-value]


def test_export_writes_the_bundle(tmp_path: Path) -> None:
    dataset_path, comparison_path, cases_path, races_root = _build(tmp_path)
    output = tmp_path / "web" / "data"
    report = export(dataset_path, comparison_path, cases_path, races_root, output)

    assert report["files"] == 6
    assert report["races"] == 1
    assert report["prediction_races"] == 1

    meta = json.loads((output / "meta.json").read_text())
    assert meta["schema_version"] == 1
    assert meta["dataset_id"] == "dataset-fixture"
    assert meta["model_index"] == {"last_value": 0}
    assert meta["source_version"] == "fixture"

    race = json.loads((output / "races" / "2023-1.json").read_text())
    assert race["laps"]["driver"] == [44, 44, 44]
    assert race["laps"]["lap"] == [1, 2, 3]
    assert race["laps"]["sec"] == [90.0, 91.0, 90.5]
    assert race["laps"]["flags"] == [0, 1, 2]
    assert race["laps"]["temp"] == [40.0, 40.0, 41.5]
    assert race["windows"][0]["hist"] == [90.0, 91.0]
    assert race["windows"][0]["off"] == 90.5

    predictions = json.loads((output / "predictions" / "2023-1.json").read_text())
    assert predictions["rows"] == [[2, "44", 0, 1, 92.35]]

    index = json.loads((output / "races" / "index.json").read_text())
    assert index[0]["id"] == "2023/1"
    assert index[0]["stint_sizes"] == [1, 2]
    assert index[0]["laps"] == 3
    assert index[0]["windows"] == 1
    assert index[0]["predictions"] == 1


def test_export_requires_a_clean_manifest(tmp_path: Path) -> None:
    dataset_path, comparison_path, cases_path, races_root = _build(tmp_path)
    manifest_path = races_root / "manifest-2023.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["failures"] = [{"season": 2023}]
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    try:
        export(dataset_path, comparison_path, cases_path, races_root, tmp_path / "out")
        raise AssertionError("expected failure")
    except ValueError as error:
        assert "failures" in str(error)

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from tyrecliff.pipeline.baseline import evaluate
from tyrecliff.pipeline.ingestion import Race, collect
from tyrecliff.pipeline.preparation import prepare


class FixtureSource:
    version = "fixture"

    def schedule(self, season: int) -> list[Race]:
        return [Race(season, 1, "Fixture Grand Prix", f"{season}-04-01")]

    def load(self, race: Race) -> dict[str, str]:
        header = (
            "DriverNumber,LapNumber,LapTime,Stint,Compound,TyreLife,TrackStatus,"
            "PitInTime,PitOutTime,IsAccurate,Time\n"
        )
        seconds = 30 if race.season == 2019 else 50
        rows = [
            f"44,{lap},0 days 00:01:{seconds + (lap >= 6) * 2},1,SOFT,{lap},1,,,True,"
            f"0 days 00:0{lap}:00\n"
            for lap in range(1, 9)
        ]
        temperature = 30 if race.season == 2019 else 50
        return {
            "laps.csv": header + "".join(rows),
            "weather_data.csv": (
                f"Time,TrackTemp\n0 days 00:07:01,{temperature + 10}\n"
                f"0 days 00:03:30,{temperature}\n0 days 00:05:00,{temperature + 5}\n"
                "0 days 00:06:25,NaN\n"
            ),
        }


class RecordingModel:
    def fit(self, features: list[list[float]], targets: list[float]) -> None:
        assert features
        assert max(targets) < 2.0

    def predict(self, features: list[list[float]]) -> list[float]:
        return [row[4] for row in features]


def test_raw_to_predictions(tmp_path: Path) -> None:
    collect(FixtureSource(), tmp_path, [2019, 2020, 2021], None)
    manifest = tmp_path / "manifest-2019-2020-2021.json"
    dataset_path = tmp_path / "dataset.json"
    dataset = prepare(manifest, dataset_path)
    assert dataset["pace_offsets"]["global_mean"] == 90.75
    first = dataset["windows"][0]
    assert first["history_laps"] == [1, 2, 3, 4, 5]
    assert first["history_track_temp_c"] == [None, None, None, 30, 35]
    assert dataset["windows"][2]["history_track_temp_c"] == [None, 30, 35, 35, 35]
    assert first["cliff_onset"] == 1
    assert dataset["coverage"]["test"]["SOFT"]["horizon_3"] == 1

    with (
        patch("tyrecliff.pipeline.baseline.make_boosting_model", side_effect=RecordingModel),
        patch("tyrecliff.pipeline.baseline.version", return_value="fixture"),
    ):
        result = evaluate(dataset_path, tmp_path / "baselines.json")
        dataset["windows"][-4]["target_seconds"][0] += 20
        dataset_path.write_text(json.dumps(dataset), encoding="utf-8")
        changed = evaluate(dataset_path, tmp_path / "changed.json")
    assert len(result["predictions"]) == 36
    assert [row["predicted_seconds"] for row in result["predictions"]] == [
        row["predicted_seconds"] for row in changed["predictions"]
    ]
    assert result["metrics"] != changed["metrics"]


def test_recurrent_training_preserves_splits_and_target_masks(tmp_path: Path) -> None:
    pytest.importorskip("numpy")
    from tyrecliff.pipeline.recurrent import train

    collect(FixtureSource(), tmp_path, [2019, 2020, 2021], None)
    dataset_path = tmp_path / "dataset.json"
    dataset = prepare(tmp_path / "manifest-2019-2020-2021.json", dataset_path)
    result = train(dataset_path, tmp_path / "recurrent.json", epochs=2)
    assert len(result["curves"]) == 4
    assert len(result["predictions"]) == 24
    assert result["split_id"] == dataset["split_id"]
    assert {row["split"] for row in result["predictions"]} == {"validation", "test"}

    for window in dataset["windows"]:
        if window["split"] != "train":
            window["target_seconds"] = [value + 100 for value in window["target_seconds"]]
    dataset_path.write_text(json.dumps(dataset), encoding="utf-8")
    changed = train(dataset_path, tmp_path / "changed.json", epochs=2)
    assert result["normalization"] == changed["normalization"]
    assert [row["predicted_seconds"] for row in result["predictions"]] == [
        row["predicted_seconds"] for row in changed["predictions"]
    ]


def test_sequence_comparison_pairs_every_model_on_the_same_windows(tmp_path: Path) -> None:
    pytest.importorskip("torch")
    pytest.importorskip("sklearn")
    from tyrecliff.pipeline.comparison import run
    from tyrecliff.pipeline.recurrent import train

    collect(FixtureSource(), tmp_path, [2019, 2020, 2021], None)
    dataset_path = tmp_path / "dataset.json"
    baselines_path = tmp_path / "baselines.json"
    scratch_path = tmp_path / "scratch.json"
    output_path = tmp_path / "comparison.json"
    dataset = prepare(tmp_path / "manifest-2019-2020-2021.json", dataset_path)
    baselines = evaluate(dataset_path, baselines_path)
    train(dataset_path, scratch_path, epochs=1)
    result = run(dataset_path, baselines_path, scratch_path, output_path, epochs=1, ablations=True)

    assert result["split_id"] == dataset["split_id"]
    # Three sequence models fit on three seeds, one epoch each.
    assert len(result["curves"]) == 9
    # Three models × four variants × three seeds, one epoch each.
    assert len(result["ablation_curves"]) == 36
    assert {row["seed"] for row in result["ablation_curves"]} == {42, 43, 44}
    assert {row["variant"] for row in result["ablation_curves"]} == {
        "shorter_history",
        "narrower_hidden",
        "track_temperature",
        "fuel_proxy",
    }
    covariates = result["ablation_covariates"]
    assert covariates["track_temperature"]["center"] == pytest.approx(100 / 3)
    assert covariates["track_temperature"]["coverage"]["validation"] == {
        "observed_timesteps": 9,
        "total_timesteps": 15,
    }
    assert covariates["fuel_proxy"]["center"] == -4
    assert len(result["input_gradients"]) == 3
    assert result["input_gradients"][0]["lap_offsets"] == [-4, -3, -2, -1, 0]
    assert len(result["predictions"]) == 8 * 12
    assert {row["stint_laps"] for row in result["metrics"]} == {None, 8}
    assert len(result["cliffs"]) == 8 * 2
    assert all(row["censored"] > 0 for row in result["cliffs"])
    assert json.loads(output_path.read_text(encoding="utf-8")) == result

    baselines["predictions"].pop()
    baselines_path.write_text(json.dumps(baselines), encoding="utf-8")
    with pytest.raises(ValueError, match="Missing 1 predictions"):
        run(dataset_path, baselines_path, scratch_path, output_path, epochs=1)

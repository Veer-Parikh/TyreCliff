import json
import math
from pathlib import Path

from tyrecliff.pipeline.ingestion import Race, collect
from tyrecliff.pipeline.preparation import prepare
from tyrecliff.pipeline.wear import evaluate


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
        return {
            "laps.csv": header + "".join(rows),
            "weather_data.csv": "Time,TrackTemp\n0 days 00:05:00,35\n",
        }


def test_wear_fit_scores_long_horizons(tmp_path: Path) -> None:
    collect(FixtureSource(), tmp_path, [2019, 2020, 2021], None)
    manifest = tmp_path / "manifest-2019-2020-2021.json"
    dataset_path = tmp_path / "dataset.json"
    prepare(manifest, dataset_path)
    output = tmp_path / "wear.json"
    result = evaluate(dataset_path, output, horizons=3, bootstraps=3, min_compound_laps=1)
    assert output.exists()
    assert result["weights"]["compounds"] == ["SOFT"]
    assert result["weights"]["recency"] in (0.0, 0.25, 0.5, 0.75, 1.0)
    models = {row["model"] for row in result["metrics"]}
    assert {"wear", "wear_bagged", "last_value", "linear_trend"} <= models
    splits = {row["split"] for row in result["metrics"]}
    assert "test" in splits and "validation" in splits
    assert all(
        math.isfinite(row["mae_seconds"]) and math.isfinite(row["rmse_seconds"])
        for row in result["metrics"]
    )
    assert result["coverage"]["test"]["n"] > 0
    assert result["conformal"]["coverage"]["test"]["n"] > 0
    assert result["seed_spread"]["1"]["mae_mean"] is not None
    stored = json.loads(output.read_text(encoding="utf-8"))
    assert stored["dataset_id"] == dataset_id_of(dataset_path)


def dataset_id_of(dataset_path: Path) -> str:
    return json.loads(dataset_path.read_text(encoding="utf-8"))["dataset_id"]

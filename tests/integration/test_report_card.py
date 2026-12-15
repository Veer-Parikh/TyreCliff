import json
from pathlib import Path

from tyrecliff.pipeline.report_card import grade

WEAR = {
    "weights": {
        "knot_ages": [4, 8, 12, 16, 20, 25, 30, 40],
        "wear": {"SOFT": [0.04, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]},
        "traffic": [0.134, 0.188],
    }
}


def _dataset() -> dict:
    """One race with a single stopover: laps 1-10, pit at 11, laps 13-22."""
    laps = []
    for lap in range(1, 23):
        if lap == 11:
            exclusions = ["pit_in"]
            stint = 1
            age = 11
        elif lap == 12:
            exclusions = ["pit_out"]
            stint = 2
            age = 0
        else:
            exclusions = []
            stint = 1 if lap <= 11 else 2
            age = lap if lap <= 11 else lap - 12
        laps.append(
            {
                "race_id": "2023/1",
                "driver": "44",
                "number": lap,
                "stint": stint,
                "compound": "SOFT",
                "tyre_age": age,
                "seconds": 90.0 + 0.05 * lap,
                "exclusions": exclusions,
            }
        )
    return {
        "schema_version": 1,
        "dataset_id": "fixture-dataset",
        "split_id": "fixture-split",
        "laps": laps,
        "windows": [
            {
                "race_id": "2023/1",
                "driver": "44",
                "cutoff_lap": 8,
                "compound": "SOFT",
                "tyre_age": 8,
                "history_seconds": [90.2, 90.25, 90.3, 90.35, 90.4],
            }
        ],
    }


def test_report_card_grades_recorded_stop(tmp_path: Path) -> None:
    dataset_path = tmp_path / "dataset.json"
    dataset_path.write_text(json.dumps(_dataset()), encoding="utf-8")
    wear_path = tmp_path / "wear.json"
    wear_path.write_text(json.dumps(WEAR), encoding="utf-8")
    output = tmp_path / "report-card.json"

    result = grade(dataset_path, output, wear_path, races_dir=tmp_path)
    assert result["summary"]["graded"] == 1
    assert result["summary"]["ungraded"] == 0
    (entry,) = result["grades"]
    assert entry["stop_lap"] == 11
    assert entry["decision_lap"] == 8
    assert entry["laps_remaining"] == 14
    assert entry["recorded_s"] > 0 and entry["stay_out_s"] > 0
    assert entry["recorded_optimal"] is False
    assert entry["optimal_at_losses"] == {"20": False, "23": False, "26": False}
    assert entry["best_window"] is None or isinstance(entry["best_window"], list)
    assert isinstance(entry["breakeven_pit_loss_s"], float)
    assert output.exists()

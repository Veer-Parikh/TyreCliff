import json

import numpy as np
import pytest
from sklearn.metrics import f1_score

from tyrecliff.models import cliff
from tyrecliff.pipeline.cliff_probability import run


def _stint_laps(race, driver, seconds, stint=1):
    return [
        {
            "race_id": race,
            "driver": driver,
            "stint": stint,
            "number": number,
            "compound": "SOFT",
            "tyre_age": number,
            "seconds": value,
            "exclusions": [],
        }
        for number, value in enumerate(seconds, start=1)
    ]


def _window(race, driver, cutoff, seconds_by_lap):
    history = [seconds_by_lap[index] for index in range(cutoff - 4, cutoff + 1)]
    return {
        "race_id": race,
        "driver": driver,
        "stint": 1,
        "compound": "SOFT",
        "tyre_age": cutoff,
        "cutoff_lap": cutoff,
        "split": "train",
        "history_laps": list(range(cutoff - 4, cutoff + 1)),
        "history_seconds": history,
        "history_track_temp_c": [30.0] * 5,
        "target_seconds": [],
        "cliff_onset": None,
        "cliff_status": "negative",
    }


PERSISTENT = [90.0] * 5 + [92.0] * 7
RECOVERED = [90.0] * 5 + [92.0] * 2 + [90.2] * 5
NEGATIVE = [90.0] * 12
CENSORED = [90.0] * 8


def test_cliff_label_splits_persistent_recovered_negative_censored():
    race = "2023/1"
    laps = []
    for driver, seconds in (
        ("1", PERSISTENT),
        ("2", RECOVERED),
        ("3", NEGATIVE),
        ("4", CENSORED),
    ):
        laps.extend(_stint_laps(race, driver, seconds))
    runs = cliff.stints_by_key(laps)
    laps_by_key = {}
    for lap in laps:
        laps_by_key.setdefault((lap["race_id"], lap["driver"], lap["stint"]), []).append(lap)
    labels = {}
    for driver in ("1", "2", "3", "4"):
        window = _window(race, driver, 5, {lap["number"]: lap["seconds"] for lap in laps})
        labels[driver] = cliff.cliff_label(window, runs, laps_by_key)
    assert labels == {"1": 1, "2": 0, "3": 0, "4": None}
    tail = _window(race, "1", 6, {lap["number"]: lap["seconds"] for lap in laps})
    assert cliff.cliff_label(tail, runs, laps_by_key) == 1
    edge = _window(race, "4", 6, {lap["number"]: lap["seconds"] for lap in laps})
    assert cliff.cliff_label(edge, runs, laps_by_key) is None


def test_design_features_and_calibration_math():
    race = "2023/1"
    window = _window(race, "1", 5, {lap: 90.0 for lap in range(1, 6)})
    features = cliff.features(window, {race: 20})
    assert len(features) == len(cliff.FEATURES)
    matrix, names = cliff.design([window], {race: 20})
    assert matrix.shape == (1, len(cliff.FEATURES) + len(cliff.COMPOUNDS))
    assert names == list(cliff.FEATURES) + list(cliff.COMPOUNDS)
    standardized, mean, spread = cliff.standardize(matrix, matrix)
    assert cliff.fit_calibration(np.array([0.1, 0.2]), np.array([1, 1])) is None
    calibrator = cliff.fit_calibration(np.array([0.1, 0.2, 0.8, 0.9]), np.array([0, 0, 1, 1]))
    assert calibrator is not None
    rows = cliff.reliability(np.array([0.2, 0.8]), np.array([0, 1]))
    assert sum(row["n"] for row in rows) == 2
    single = cliff.metrics(np.array([0.5, 0.5]), np.array([1, 1]))
    assert single["auc"] is None and single["base_rate"] == 1.0


def _synthetic_dataset():
    laps = []
    windows = []
    driver = 0
    for split, stints in (("train", 60), ("validation", 20), ("test", 20)):
        for index in range(stints):
            driver += 1
            race = f"20{3 + index % 3}/1"
            if index % 4 == 0:
                seconds, cutoffs = PERSISTENT, (5, 6)
            elif index % 4 == 1:
                seconds, cutoffs = RECOVERED, (5,)
            elif index % 4 == 2:
                seconds, cutoffs = NEGATIVE, (5, 6)
            else:
                seconds, cutoffs = CENSORED, (6,)
            laps.extend(_stint_laps(race, str(driver), seconds))
            seconds_by_lap = {lap: value for lap, value in enumerate(seconds, start=1)}
            for cutoff in cutoffs:
                window = _window(race, str(driver), cutoff, seconds_by_lap)
                window["split"] = split
                windows.append(window)
    return {
        "schema_version": 1,
        "dataset_id": "synthetic",
        "split_id": "synthetic",
        "laps": laps,
        "windows": windows,
    }


def test_pipeline_writes_calibration_artifact_deterministically(tmp_path):
    dataset_path = tmp_path / "dataset.json"
    dataset_path.write_text(json.dumps(_synthetic_dataset()), encoding="utf-8")
    output = tmp_path / "cliff.json"
    plot = tmp_path / "reliability.png"
    result = run(dataset_path, output, plot)
    assert output.exists() and plot.exists()
    assert set(result["splits"]) == {"validation", "test"}
    for name, entry in result["splits"].items():
        assert entry["n"] == sum(row["n"] for row in entry["reliability"])
        assert 0.0 <= entry["calibrated"]["brier"] <= 1.0
        assert 0.0 <= entry["calibrated"]["auc"] <= 1.0
    again = run(dataset_path, tmp_path / "again.json")
    assert again["splits"] == result["splits"]


def test_select_threshold_beats_half_on_separable_scores():
    probabilities = np.array([0.9, 0.7, 0.4, 0.2, 0.15, 0.1])
    y = np.array([1, 1, 0, 1, 0, 0])
    threshold = cliff.select_threshold(probabilities, y)
    assert threshold < 0.5
    assert f1_score(y, probabilities >= threshold) >= f1_score(y, probabilities >= 0.5)


def test_features_carry_phase_and_spread():
    window = {
        "race_id": "2023/1",
        "driver": "44",
        "stint": 1,
        "cutoff_lap": 10,
        "compound": "SOFT",
        "tyre_age": 10,
        "history_seconds": [90.0, 90.5, 91.0, 91.5, 92.0],
        "history_track_temp_c": [30.0] * 5,
    }
    values = cliff.features(window, {"2023/1": 50})
    assert len(values) == len(cliff.FEATURES)
    assert values[cliff.FEATURES.index("race_phase")] == 0.2
    assert values[cliff.FEATURES.index("history_spread")] == pytest.approx(
        float(np.std(window["history_seconds"]))
    )

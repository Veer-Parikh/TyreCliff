from copy import deepcopy
from unittest import TestCase

from tyrecliff.pipeline.baseline import validate_windows


def test_future_and_wrong_race_partition_are_rejected() -> None:
    dataset = {
        "splits": {"2022/1": "train", "2023/1": "validation", "2024/1": "test"},
        "settings": {"history": 2, "horizon": 3},
        "windows": [
            {
                "race_id": "2024/1",
                "split": "test",
                "driver": "44",
                "cutoff_lap": 5,
                "history_laps": [4, 5],
                "history_seconds": [90, 91],
                "history_residuals": [0, 1],
                "target_seconds": [92],
            }
        ],
    }
    validate_windows(dataset)
    check = TestCase()
    leaky = deepcopy(dataset)
    leaky["windows"][0]["history_laps"] = [5, 6]
    with check.assertRaisesRegex(ValueError, "extends past the cutoff"):
        validate_windows(leaky)
    leaky = deepcopy(dataset)
    leaky["windows"][0]["split"] = "train"
    with check.assertRaisesRegex(ValueError, "does not belong"):
        validate_windows(leaky)

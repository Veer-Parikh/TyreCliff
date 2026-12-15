import json
import logging
import math
from collections import defaultdict
from importlib.metadata import version
from pathlib import Path

from tyrecliff.core.artifacts import atomic_write, json_text
from tyrecliff.models.baselines import (
    BOOST_SETTINGS,
    lag_features,
    last_value,
    linear_trend,
    make_boosting_model,
)

logger = logging.getLogger(__name__)
MODELS = ("last_value", "linear_trend", "gradient_boosting")


def validate_windows(dataset: dict) -> None:
    partitions = {"train": [], "validation": [], "test": []}
    for race, split in dataset["splits"].items():
        partitions[split].append(int(race.split("/")[0]))
    train, validation, test = partitions.values()
    if not (
        train
        and validation
        and test
        and max(train) < min(validation)
        and max(validation) < min(test)
    ):
        raise ValueError("Dataset split is missing a partition or violates season chronology")
    history_size = dataset["settings"]["history"]
    seen = set()
    for window in dataset["windows"]:
        race = window["race_id"]
        if dataset["splits"].get(race) != window["split"]:
            raise ValueError(f"Race {race} does not belong to window partition")
        cutoff = window["cutoff_lap"]
        identity = (race, window["driver"], cutoff)
        if identity in seen:
            raise ValueError(f"Duplicate window: {identity}")
        seen.add(identity)
        if (
            window["history_laps"] != list(range(cutoff - history_size + 1, cutoff + 1))
            or len(window["history_seconds"]) != history_size
            or len(window["history_residuals"]) != history_size
        ):
            raise ValueError(f"Input history has a gap or extends past the cutoff: {identity}")
        if len(window["target_seconds"]) > dataset["settings"]["horizon"]:
            raise ValueError(f"Target exceeds forecast horizon: {identity}")


def _delta_history(window: dict) -> list[float]:
    """Lap times relative to the last observed lap: the delta framing target."""
    last = window["history_seconds"][-1]
    return [seconds - last for seconds in window["history_seconds"]]


def evaluate(dataset_path: Path, output_path: Path, target_mode: str = "pace_offset") -> dict:
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    if dataset["schema_version"] != 1:
        raise ValueError("Unsupported prepared schema")
    validate_windows(dataset)
    windows = dataset["windows"]
    compounds = sorted({w["compound"] for w in windows if w["split"] == "train"})
    predictions = []
    errors: dict[tuple, list[float]] = defaultdict(list)
    for horizon in range(1, dataset["settings"]["horizon"] + 1):
        eligible = [w for w in windows if len(w["target_seconds"]) >= horizon]
        training = [w for w in eligible if w["split"] == "train"]
        scoring = [w for w in eligible if w["split"] in {"validation", "test"}]
        if not training or {w["split"] for w in scoring} != {"validation", "test"}:
            raise ValueError(f"Horizon {horizon} needs labelled windows in all three partitions")
        delta = target_mode == "delta"
        history_of = _delta_history if delta else (lambda window: window["history_residuals"])
        offset_of = (
            (lambda window: window["history_seconds"][-1])
            if delta
            else (lambda window: window["pace_offset"])
        )
        model = make_boosting_model()
        model.fit(
            [lag_features({**w, "history_residuals": history_of(w)}, compounds) for w in training],
            [w["target_seconds"][horizon - 1] - offset_of(w) for w in training],
        )
        boosted = model.predict(
            [lag_features({**w, "history_residuals": history_of(w)}, compounds) for w in scoring]
        )
        for window, residual in zip(scoring, boosted, strict=True):
            history = window["history_seconds"]
            actual = window["target_seconds"][horizon - 1]
            forecasts = (
                last_value(history, horizon),
                linear_trend(history, horizon),
                float(residual) + offset_of(window),
            )
            for name, forecast in zip(MODELS, forecasts, strict=True):
                predictions.append(
                    {
                        "race_id": window["race_id"],
                        "driver": window["driver"],
                        "cutoff_lap": window["cutoff_lap"],
                        "split": window["split"],
                        "compound": window["compound"],
                        "horizon": horizon,
                        "model": name,
                        "actual_seconds": actual,
                        "predicted_seconds": forecast,
                    }
                )
                errors[(window["split"], window["compound"], horizon, name)].append(
                    forecast - actual
                )
        logger.info(
            "baseline_horizon horizon=%s train=%s scored=%s", horizon, len(training), len(scoring)
        )
    metrics = [
        {
            "split": split,
            "compound": compound,
            "horizon": horizon,
            "model": model,
            "n": len(values),
            "mae_seconds": math.fsum(abs(error) for error in values) / len(values),
            "rmse_seconds": math.sqrt(math.fsum(error * error for error in values) / len(values)),
        }
        for (split, compound, horizon, model), values in sorted(errors.items())
    ]
    result = {
        "schema_version": 1,
        "dataset_id": dataset["dataset_id"],
        "split_id": dataset["split_id"],
        "scikit_learn_version": version("scikit-learn"),
        "boost_settings": BOOST_SETTINGS,
        "target_mode": target_mode,
        "metrics": metrics,
        "predictions": predictions,
    }
    atomic_write(output_path, lambda path: path.write_text(json_text(result), encoding="utf-8"))
    logger.info("baselines_finished predictions=%s output=%s", len(predictions), output_path)
    return result

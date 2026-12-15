"""Validate prediction pairing and summarize held-out forecast errors."""

import math
from collections import Counter, defaultdict

from tyrecliff.features.windows import cliff_onset


def window_key(row: dict) -> tuple:
    return row["race_id"], row["driver"], row["cutoff_lap"]


def compare_predictions(
    dataset: dict, predictions: list[dict], model_names: tuple[str, ...]
) -> list[dict]:
    stints = Counter((lap["race_id"], lap["driver"], lap["stint"]) for lap in dataset["laps"])
    expected = {
        (*window_key(window), horizon): (window, actual)
        for window in dataset["windows"]
        if window["split"] in {"validation", "test"}
        for horizon, actual in enumerate(window["target_seconds"], start=1)
    }
    seen = {model: set() for model in model_names}
    errors = defaultdict(list)
    for prediction in predictions:
        key = (*window_key(prediction), prediction["horizon"])
        model = prediction["model"]
        if key not in expected or model not in seen or key in seen[model]:
            raise ValueError(f"Unexpected or duplicate prediction for {model}: {key}")
        window, actual = expected[key]
        forecast = prediction["predicted_seconds"]
        if (
            prediction["split"] != window["split"]
            or prediction["compound"] != window["compound"]
            or prediction["actual_seconds"] != actual
            or not math.isfinite(forecast)
        ):
            raise ValueError(f"Prediction disagrees with prepared dataset for {model}: {key}")
        seen[model].add(key)
        stint_laps = stints[(window["race_id"], window["driver"], window["stint"])]
        if not stint_laps:
            raise ValueError(f"Prepared stint missing for {key}")
        group = (model, window["split"], window["compound"], prediction["horizon"])
        errors[(*group, 0)].append(forecast - actual)
        errors[(*group, stint_laps)].append(forecast - actual)
    for model, keys in seen.items():
        if keys != expected.keys():
            raise ValueError(f"Missing {len(expected.keys() - keys)} predictions for {model}")

    return [
        {
            "model": model,
            "split": split,
            "compound": compound,
            "horizon": horizon,
            "stint_laps": stint_laps or None,
            "n": len(values),
            "mae_seconds": math.fsum(map(abs, values)) / len(values),
            "rmse_seconds": math.sqrt(math.fsum(value**2 for value in values) / len(values)),
        }
        for (model, split, compound, horizon, stint_laps), values in sorted(errors.items())
    ]


def compare_cliffs(dataset: dict, predictions: list[dict], model_names: tuple[str, ...]) -> list:
    """Classify confirmed events and negatives, with separate censoring counts."""
    forecasts = defaultdict(dict)
    for row in predictions:
        forecasts[(row["model"], *window_key(row))][row["horizon"]] = row["predicted_seconds"]
    threshold = dataset["settings"]["cliff_seconds"]
    results = []
    for model in model_names:
        summaries = defaultdict(Counter)
        for window in dataset["windows"]:
            if window["split"] == "train":
                continue
            summary = summaries[window["split"], window["compound"]]
            status = window["cliff_status"]
            summary[status] += 1
            if status == "censored":
                continue
            paired = forecasts[model, *window_key(window)]
            prefix = [paired[lead] for lead in sorted(paired)]
            predicted = cliff_onset(window["history_seconds"], prefix, threshold)
            actual = window["cliff_onset"]
            if actual is not None and predicted is not None:
                summary["matched"] += 1
                summary["absolute_onset_error"] += abs(actual - predicted)
            elif actual is not None:
                summary["missed"] += 1
            elif predicted is not None:
                summary["false_alarm"] += 1
        for (split, compound), counts in sorted(summaries.items()):
            matched = counts["matched"]
            results.append(
                {
                    "model": model,
                    "split": split,
                    "compound": compound,
                    **{
                        key: counts[key]
                        for key in (
                            "observed",
                            "negative",
                            "censored",
                            "matched",
                            "missed",
                            "false_alarm",
                        )
                    },
                    "onset_mae_laps": counts["absolute_onset_error"] / matched if matched else None,
                }
            )
    return results

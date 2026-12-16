"""Labels, features and calibration math for the persistent-cliff probability."""

from __future__ import annotations

import logging
import math
from math import isfinite
from statistics import median

import numpy as np

from tyrecliff.features.windows import CLIFF_SECONDS, cliff_onset

logger = logging.getLogger(__name__)
RECOVERY_SECONDS = 0.5
RECOVERY_WINDOW = 5
HORIZON = 5
BINS = 10
FEATURES = (
    "history_slope",
    "history_deviation",
    "history_spread",
    "recent_delta",
    "race_phase",
    "tyre_age",
    "laps_remaining",
    "track_temp",
    "cutoff_lap",
)
COMPOUNDS = ("SOFT", "MEDIUM", "HARD", "INTERMEDIATE")


def stints_by_key(laps: list[dict]) -> dict:
    """(race, driver, stint) -> contiguous non-excluded lap runs around the cutoff."""
    by_stint: dict = {}
    for lap in laps:
        by_stint.setdefault((lap["race_id"], lap["driver"], lap["stint"]), []).append(lap)
    runs: dict = {}
    for key, stint_laps in by_stint.items():
        stint_laps.sort(key=lambda item: item["number"])
        current: list = []
        for lap in stint_laps:
            if lap["exclusions"]:
                if current:
                    runs.setdefault(key, []).append(current)
                    current = []
                continue
            current.append(lap)
        if current:
            runs.setdefault(key, []).append(current)
    return {key: [run for run in value if run] for key, value in runs.items()}


def run_for(runs: dict, key: tuple, cutoff: int) -> list[dict]:
    for run in runs.get(key, []):
        if run[0]["number"] <= cutoff <= run[-1]["number"]:
            return run
    return []


def cliff_label(
    window: dict,
    runs: dict,
    laps_by_key: dict,
    horizon: int = HORIZON,
) -> int | None:
    """1 persistent onset within the horizon, 0 no onset, None censored."""
    key = (window["race_id"], window["driver"], window["stint"])
    run = run_for(runs, key, window["cutoff_lap"])
    future = [
        lap["seconds"]
        for lap in run
        if lap["number"] > window["cutoff_lap"] and lap["number"] <= window["cutoff_lap"] + horizon
    ]
    if len(future) < horizon:
        return None
    history = window["history_seconds"]
    onset = cliff_onset(history, future, CLIFF_SECONDS)
    if onset is None:
        return 0
    cliff_lap = window["cutoff_lap"] + onset
    baseline = median(history)
    followup = [
        lap["seconds"]
        for lap in laps_by_key.get(key, [])
        if cliff_lap < lap["number"] <= cliff_lap + RECOVERY_WINDOW and not lap["exclusions"]
    ]
    if not followup:
        return None
    recovered = any(seconds <= baseline + RECOVERY_SECONDS for seconds in followup)
    return 0 if recovered else 1


def history_slope(history: list[float]) -> float:
    n = len(history)
    mean_x = (n - 1) / 2
    mean_y = sum(history) / n
    denominator = sum((index - mean_x) ** 2 for index in range(n))
    if denominator == 0:
        return 0.0
    numerator = sum((index - mean_x) * (seconds - mean_y) for index, seconds in enumerate(history))
    return numerator / denominator


def features(window: dict, scheduled: dict) -> list[float]:
    history = window["history_seconds"]
    temperatures = window.get("history_track_temp_c") or []
    mean_history = sum(history) / len(history)
    spread = math.sqrt(sum((seconds - mean_history) ** 2 for seconds in history) / len(history))
    recent = sum(history[-3:]) / 3
    older = sum(history[:2]) / 2
    values = [
        history_slope(history),
        history[-1] - median(history),
        spread,
        recent - older,
        window["cutoff_lap"] / scheduled[window["race_id"]],
        float(window["tyre_age"]),
        float(scheduled[window["race_id"]] - window["cutoff_lap"]),
        sum(temperatures) / len(temperatures) if temperatures else 0.0,
        float(window["cutoff_lap"]),
    ]
    if any(not isfinite(value) for value in values):
        raise ValueError(f"Non-finite cliff features at {window['race_id']}")
    return values


def compound_onehot(window: dict) -> list[float]:
    return [1.0 if window["compound"] == name else 0.0 for name in COMPOUNDS]


def design(windows: list[dict], scheduled: dict) -> tuple:
    matrix = [features(window, scheduled) + compound_onehot(window) for window in windows]
    return np.asarray(matrix, dtype=float), list(FEATURES) + list(COMPOUNDS)


def standardize(matrix: np.ndarray, reference: np.ndarray) -> tuple:
    mean = reference.mean(axis=0)
    spread = reference.std(axis=0)
    spread[spread == 0] = 1.0
    return (matrix - mean) / spread, mean, spread


def fit_logistic(x: np.ndarray, y: np.ndarray):
    from sklearn.linear_model import LogisticRegression

    try:
        model = LogisticRegression(alpha=1.0, max_iter=2000)
    except TypeError:  # scikit-learn before 1.10 spells the inverse regularisation C
        model = LogisticRegression(C=1.0, max_iter=2000)
    model.fit(x, y)
    return model


def fit_gbm(x: np.ndarray, y: np.ndarray):
    """Gradient-boosted risk model; shallow and capped to stay inside noise."""
    from sklearn.ensemble import HistGradientBoostingClassifier

    model = HistGradientBoostingClassifier(
        max_iter=200, learning_rate=0.05, max_depth=3, random_state=0
    )
    model.fit(x, y)
    return model


def select_threshold(probabilities: np.ndarray, y: np.ndarray) -> float:
    """F1-maximising decision threshold on the split the threshold is fitted on."""
    from sklearn.metrics import f1_score

    candidates = np.unique(np.quantile(probabilities, np.linspace(0.5, 0.995, 40)))
    return float(max(candidates, key=lambda t: f1_score(y, (probabilities >= t).astype(int))))


def fit_calibration(probabilities: np.ndarray, y: np.ndarray):
    """Isotonic recalibration on the validation split; identity when unusable."""
    from sklearn.isotonic import IsotonicRegression

    if len(set(y.tolist())) < 2:
        return None
    calibrator = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0)
    calibrator.fit(probabilities, y)
    return calibrator


def apply_calibration(calibrator, probabilities: np.ndarray) -> np.ndarray:
    if calibrator is None:
        return probabilities
    return np.asarray(calibrator.predict(probabilities), dtype=float)


def reliability(probabilities: np.ndarray, y: np.ndarray, bins: int = BINS) -> list[dict]:
    rows = []
    for index in range(bins):
        lower = index / bins
        upper = (index + 1) / bins
        if index == 0:
            mask = probabilities <= upper
        elif index == bins - 1:
            mask = probabilities > lower
        else:
            mask = (probabilities > lower) & (probabilities <= upper)
        count = int(mask.sum())
        rows.append(
            {
                "lower": round(lower, 3),
                "upper": round(upper, 3),
                "n": count,
                "predicted": round(float(probabilities[mask].mean()), 4) if count else None,
                "observed": round(float(y[mask].mean()), 4) if count else None,
            }
        )
    return rows


def metrics(probabilities: np.ndarray, y: np.ndarray, threshold: float = 0.5) -> dict:
    from sklearn.metrics import roc_auc_score

    clipped = np.clip(probabilities, 1e-6, 1 - 1e-6)
    predicted = (probabilities >= threshold).astype(int)
    true_positive = int(((predicted == 1) & (y == 1)).sum())
    false_positive = int(((predicted == 1) & (y == 0)).sum())
    false_negative = int(((predicted == 0) & (y == 1)).sum())
    result = {
        "n": int(len(y)),
        "base_rate": round(float(y.mean()), 4) if len(y) else None,
        "brier": round(float(((probabilities - y) ** 2).mean()), 4) if len(y) else None,
        "log_loss": round(float(-np.mean(y * np.log(clipped) + (1 - y) * np.log(1 - clipped))), 4)
        if len(y)
        else None,
        "precision": round(true_positive / (true_positive + false_positive), 4)
        if true_positive + false_positive
        else None,
        "recall": round(true_positive / (true_positive + false_negative), 4)
        if true_positive + false_negative
        else None,
    }
    if len(set(y.tolist())) == 2:
        result["auc"] = round(float(roc_auc_score(y, probabilities)), 4)
    else:
        result["auc"] = None
    return result

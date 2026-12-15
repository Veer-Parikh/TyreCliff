"""Long-horizon evaluation of the wear decomposition against copied-lap baselines.

The prepared windows only carry one-to-three-lap targets, so horizons beyond
that are scored against the lap table directly: a window qualifies at horizon h
when the lap at cutoff+h is eligible and stays on the same stint. Fit uses the
train and validation seasons (the review's 2023-24 instruction); the 2025 test
split is the honest evaluation and validation metrics are training diagnostics.

A forecast is the history level, shifted by the recency deviation, plus the
absolute wear-curve value and fuel burn at the target lap. With a flat curve and
recency one this reduces to copying recent pace; with a clean curve the structure
carries the degradation a copied lap cannot see.
"""

import json
import logging
import math
from collections import defaultdict
from pathlib import Path

import numpy as np

from tyrecliff.core.artifacts import atomic_write, json_text
from tyrecliff.models.baselines import last_value, linear_trend
from tyrecliff.models.wear import RHO_GRID, curve_value, fit, wear_basis

logger = logging.getLogger(__name__)
HORIZONS = 15
Z80 = 1.2816
Z95 = 1.9600


def _lap_tables(dataset):
    """Eligible laps by (race, driver, lap) and by race, in lap order."""
    table = {}
    by_race = defaultdict(list)
    for lap in dataset["laps"]:
        if lap["exclusions"]:
            continue
        table[(lap["race_id"], lap["driver"], lap["number"])] = lap
        by_race[lap["race_id"]].append(lap)
    for laps in by_race.values():
        laps.sort(key=lambda entry: entry["number"])
    return table, by_race


def _history(window, table):
    """Tyre ages and the mean history lap that anchors the fuel reference."""
    ages = [
        table[(window["race_id"], window["driver"], lap)]["tyre_age"]
        for lap in window["history_laps"]
    ]
    reference = sum(window["history_laps"]) / len(window["history_laps"])
    return ages, reference


def _level(model, window, ages, reference):
    """History level and its recent deviation, measured against the structure."""
    basis = np.array([wear_basis(age, model.knot_ages) for age in ages])
    lap_lags = np.array(window["history_laps"], dtype=float) - reference
    structured = basis @ model.wear[window["compound"]]
    residual = np.array(window["history_seconds"]) - structured - model.fuel * lap_lags
    mu = float(residual.mean())
    recent = float(residual[-3:].mean()) - mu
    return mu, recent


def _recency(model, windows, table):
    """Pick the recency weight on train windows by one-to-three-lap MAE."""
    scores = {rho: [0.0, 0] for rho in RHO_GRID}
    for window in windows:
        if window["split"] != "train" or window["compound"] not in model.compounds:
            continue
        ages, reference = _history(window, table)
        mu, recent = _level(model, window, ages, reference)
        for horizon, actual in enumerate(window["target_seconds"], start=1):
            target = table.get(
                (window["race_id"], window["driver"], window["cutoff_lap"] + horizon)
            )
            if target is None:
                continue
            base = (
                mu
                + curve_value(
                    model.wear[window["compound"]], target["tyre_age"], model.knot_ages
                )
                + model.fuel * (target["number"] - reference)
            )
            for rho in RHO_GRID:
                scores[rho][0] += abs(base + rho * recent - actual)
                scores[rho][1] += 1
    return min((total / n if n else math.inf, rho) for rho, (total, n) in scores.items())[1]

def evaluate(
    dataset_path: Path,
    output_path: Path,
    horizons: int = HORIZONS,
    bootstraps: int = 40,
    seed: int = 42,
    min_compound_laps: int = 500,
) -> dict:
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    if dataset["schema_version"] != 1:
        raise ValueError("Unsupported prepared schema")
    if horizons < 1 or bootstraps < 1:
        raise ValueError("Horizons and bootstraps must be positive")
    table, by_race = _lap_tables(dataset)
    train_races = [
        race for race, split in dataset["splits"].items() if split in ("train", "validation")
    ]
    race_rows = {
        race: [
            {
                "group": (race, lap["driver"]),
                "compound": lap["compound"],
                "age": lap["tyre_age"],
                "race_lap": lap["number"],
                "seconds": lap["seconds"],
            }
            for lap in by_race[race]
        ]
        for race in train_races
    }
    rows = [row for race in train_races for row in race_rows[race]]
    model, _ = fit(rows, minimum_laps=min_compound_laps)
    if not model.compounds:
        raise ValueError("No compound carries enough training laps for a wear curve")
    model = model.with_recency(_recency(model, dataset["windows"], table))

    rng = np.random.default_rng(seed)
    replicates = []
    for _ in range(bootstraps):
        sample = rng.integers(0, len(train_races), len(train_races))
        sample_rows = [row for index in sample for row in race_rows[train_races[index]]]
        _, coefficients = fit(sample_rows, minimum_laps=min_compound_laps)
        block = 1 + len(model.knot_ages)
        replicates.append(
            {
                "wear": {
                    name: coefficients[i * block : (i + 1) * block]
                    for i, name in enumerate(model.compounds)
                },
                "fuel": float(coefficients[-1]),
            }
        )
    fuel_sd = float(np.std([rep["fuel"] for rep in replicates])) if replicates else 0.0

    errors = defaultdict(lambda: [0.0, 0.0, 0])
    covered = defaultdict(lambda: [0, 0, 0])
    horizon_counts = defaultdict(int)
    for window in dataset["windows"]:
        if window["split"] == "train" or window["compound"] not in model.compounds:
            continue
        ages, reference = _history(window, table)
        mu, recent = _level(model, window, ages, reference)
        wear_vector = model.wear[window["compound"]]
        rep_parts = []
        if window["split"] == "test":
            history_basis = np.array([wear_basis(age, model.knot_ages) for age in ages])
            history_lags = np.array(window["history_laps"], dtype=float) - reference
            history_seconds = np.array(window["history_seconds"])
            for rep in replicates:
                structured = history_basis @ rep["wear"][window["compound"]]
                residual = history_seconds - structured - rep["fuel"] * history_lags
                rep_mu = float(residual.mean())
                rep_parts.append(
                    (rep["fuel"], rep_mu, float(residual[-3:].mean()) - rep_mu)
                )
        for horizon in range(1, horizons + 1):
            target = table.get(
                (window["race_id"], window["driver"], window["cutoff_lap"] + horizon)
            )
            if target is None or target["stint"] != window["stint"]:
                continue
            actual = target["seconds"]
            lap_lag = target["number"] - reference
            point = (
                mu
                + model.recency * recent
                + curve_value(wear_vector, target["tyre_age"], model.knot_ages)
                + model.fuel * lap_lag
            )
            for name, forecast in (
                ("last_value", last_value(window["history_seconds"], horizon)),
                ("linear_trend", linear_trend(window["history_seconds"], horizon)),
                ("wear", point),
            ):
                bucket = errors[(window["split"], horizon, name)]
                bucket[0] += abs(forecast - actual)
                bucket[1] += (forecast - actual) ** 2
                bucket[2] += 1
            horizon_counts[horizon] += 1
            if not rep_parts:
                continue
            predictions = np.array(
                [
                    rep_mu
                    + model.recency * rep_recent
                    + curve_value(
                        rep["wear"][window["compound"]], target["tyre_age"], model.knot_ages
                    )
                    + rep["fuel"] * lap_lag
                    for rep, (_, rep_mu, rep_recent) in zip(replicates, rep_parts)
                ]
            )
            spread = math.sqrt(float(predictions.var()) + model.sigma**2)
            band = covered[window["split"]]
            band[0] += int(abs(point - actual) <= Z80 * spread)
            band[1] += int(abs(point - actual) <= Z95 * spread)
            band[2] += 1
    metrics = [
        {
            "split": split,
            "horizon": horizon,
            "model": name,
            "n": count,
            "mae_seconds": total / count,
            "rmse_seconds": math.sqrt(square / count),
        }
        for (split, horizon, name), (total, square, count) in sorted(errors.items())
        if count
    ]
    result = {
        "schema_version": 1,
        "dataset_id": dataset["dataset_id"],
        "split_id": dataset["split_id"],
        "settings": {
            "horizons": horizons,
            "bootstraps": bootstraps,
            "seed": seed,
            "train_splits": ["train", "validation"],
            "note": "validation metrics are training diagnostics; test is the held-out evaluation",
        },
        "weights": {
            "compounds": list(model.compounds),
            "knot_ages": list(model.knot_ages),
            "wear": {name: vector.tolist() for name, vector in model.wear.items()},
            "fuel": model.fuel,
            "sigma": model.sigma,
            "recency": model.recency,
        },
        "bootstrap": {"replicates": bootstraps, "fuel_sd": fuel_sd},
        "coverage": {
            split: {
                "n": total,
                "within_80": within80,
                "within_95": within95,
                "rate_80": round(within80 / total, 4) if total else None,
                "rate_95": round(within95 / total, 4) if total else None,
            }
            for split, (within80, within95, total) in sorted(covered.items())
        },
        "horizon_counts": {str(h): n for h, n in sorted(horizon_counts.items())},
        "metrics": metrics,
    }
    atomic_write(output_path, lambda path: path.write_text(json_text(result), encoding="utf-8"))
    logger.info(
        "wear_evaluated horizons=%s bootstraps=%s metrics=%s coverage=%s",
        horizons,
        bootstraps,
        len(metrics),
        result["coverage"],
    )
    return result
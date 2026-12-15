"""Long-horizon evaluation of the wear decomposition against copied-lap baselines.

The prepared windows only carry one-to-three-lap targets, so horizons beyond
that are scored against the lap table directly: a window qualifies at horizon h
when the lap at cutoff+h is eligible and stays on the same stint. Fit uses the
train and validation seasons (the review's 2023-24 instruction); the 2025 test
split is the honest evaluation and validation metrics are training diagnostics.

A forecast is the history level, shifted by the recency deviation, plus the
structured pace shape at the target lap: compound intercept, wear curve and
warm-up penalty. With a flat curve and recency one this reduces to copying
recent pace; dirty-air flags act as nuisance covariates at fit time.
"""

import csv
import io
import json
import logging
import math
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from tyrecliff.core.artifacts import atomic_write, json_text
from tyrecliff.models.baselines import last_value, linear_trend
from tyrecliff.models.wear import (
    RHO_GRID,
    TRAFFIC_COLUMNS,
    WARMUP_AGES,
    curve_value,
    fit,
    warmup_penalty,
    wear_basis,
)

logger = logging.getLogger(__name__)
HORIZONS = 15
Z80 = 1.2816
Z95 = 1.9600
CURVE_SD_AGE = 20


def _lap_tables(dataset):
    """Eligible laps by (race, driver, lap) and by (race, lap)."""
    table = {}
    by_cell = defaultdict(list)
    for lap in dataset["laps"]:
        if lap["exclusions"]:
            continue
        table[(lap["race_id"], lap["driver"], lap["number"])] = lap
        by_cell[(lap["race_id"], lap["number"])].append(lap)
    return table, by_cell


def _history(window, table):
    """Tyre ages of the five observed history laps."""
    return [
        table[(window["race_id"], window["driver"], lap)]["tyre_age"]
        for lap in window["history_laps"]
    ]


def _structure(model, window, ages):
    basis = np.array([wear_basis(age, model.knot_ages) for age in ages])
    return (
        basis @ model.wear[window["compound"]]
        + model.intercepts[window["compound"]]
        + np.array([warmup_penalty(model.warmup, age) for age in ages])
    )


def _level(model, window, ages):
    """History level and its recent deviation, measured against the structure."""
    structured = _structure(model, window, ages)
    residual = np.array(window["history_seconds"]) - structured
    mu = float(residual.mean())
    recent = float(residual[-3:].mean()) - mu
    return mu, recent


def _recency(model, windows, table, fuel_slope):
    """Pick the recency weight on train windows by one-to-three-lap MAE."""
    scores = {rho: [0.0, 0] for rho in RHO_GRID}
    for window in windows:
        if window["split"] != "train" or window["compound"] not in model.compounds:
            continue
        ages = _history(window, table)
        mu, recent = _level(model, window, ages)
        for horizon, actual in enumerate(window["target_seconds"], start=1):
            target = table.get(
                (window["race_id"], window["driver"], window["cutoff_lap"] + horizon)
            )
            if target is None:
                continue
            base = (
                mu
                + model.pace(window["compound"], target["tyre_age"])
                + fuel_slope * (target["number"] - window["cutoff_lap"])
            )
            for rho in RHO_GRID:
                scores[rho][0] += abs(base + rho * recent - actual)
                scores[rho][1] += 1
    return min((total / n if n else math.inf, rho) for rho, (total, n) in scores.items())[1]

def _gap_map(raw_dir: Path, race_id: str) -> dict:
    """(driver, lap) -> gap to the car ahead in seconds, from the race zip."""
    season, round_number = race_id.split("/")
    path = raw_dir / season / f"round-{int(round_number):02d}-race.zip"
    if not path.exists():
        return {}
    with ZipFile(path) as archive:
        if "gaps.csv" not in archive.namelist():
            return {}
        rows = csv.DictReader(io.StringIO(archive.read("gaps.csv").decode()))
        return {
            (str(int(row["DriverNumber"])), int(row["LapNumber"])): float(row["Interval"])
            for row in rows
        }


def _traffic_flags(gaps, driver, lap_number):
    """Dirty-air nuisance flags for one lap; missing gap data yields none."""
    gap = gaps.get((driver, lap_number))
    if gap is None:
        return {}
    return {"dirty_air": gap < 2.0, "very_close": gap < 1.0}

def _fuel_slope(laps, races) -> float:
    """Fuel/track-evolution slope per race lap, from cell-effect series.

    Driver-race means are removed first, then cell means over drivers per
    (race, lap); the common series is regressed on lap number within races.
    The variation is common to every driver, so the wear curves never see it
    and it cannot be confounded with tyre age the way a pooled coefficient can.
    """
    unit: dict = {}
    for lap in laps:
        if lap["exclusions"] or lap["race_id"] not in races:
            continue
        unit.setdefault((lap["race_id"], lap["driver"]), []).append(lap["seconds"])
    unit_mean = {key: sum(v) / len(v) for key, v in unit.items()}
    cells: dict = {}
    for lap in laps:
        if lap["exclusions"] or lap["race_id"] not in races:
            continue
        residual = lap["seconds"] - unit_mean[(lap["race_id"], lap["driver"])]
        cells.setdefault((lap["race_id"], lap["number"]), []).append(residual)
    per_race: dict = {}
    for (race, lap_number), values in cells.items():
        per_race.setdefault(race, []).append((lap_number, sum(values) / len(values)))
    xs: list = []
    ys: list = []
    for pairs in per_race.values():
        mean_lap = sum(lap for lap, _ in pairs) / len(pairs)
        mean_value = sum(value for _, value in pairs) / len(pairs)
        xs.extend(lap - mean_lap for lap, _ in pairs)
        ys.extend(value - mean_value for _, value in pairs)
    denominator = sum(x * x for x in xs)
    return sum(x * y for x, y in zip(xs, ys)) / denominator if denominator else 0.0


def evaluate(
    dataset_path: Path,
    output_path: Path,
    horizons: int = HORIZONS,
    bootstraps: int = 40,
    seed: int = 42,
    min_compound_laps: int = 500,
    raw_dir: Path = Path("data/raw"),
) -> dict:
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    if dataset["schema_version"] != 1:
        raise ValueError("Unsupported prepared schema")
    if horizons < 1 or bootstraps < 1:
        raise ValueError("Horizons and bootstraps must be positive")
    table, by_cell = _lap_tables(dataset)
    train_races = [
        race for race, split in dataset["splits"].items() if split in ("train", "validation")
    ]
    gap_maps = {race: _gap_map(raw_dir, race) for race in train_races}
    fuel_slope = _fuel_slope(dataset["laps"], set(train_races))
    cell_rows = {
        cell: [
            {
                "group": cell,
                "unit": (cell[0], lap["driver"]),
                "compound": lap["compound"],
                "age": lap["tyre_age"],
                "seconds": lap["seconds"],
                **_traffic_flags(
                    gap_maps.get(cell[0], {}), lap["driver"], lap["number"]
                ),
            }
            for lap in laps
        ]
        for cell, laps in by_cell.items()
    }
    rows = [
        row
        for cell, cell_laps in cell_rows.items()
        if cell[0] in train_races
        for row in cell_laps
    ]
    model, _ = fit(rows, minimum_laps=min_compound_laps)
    if not model.compounds:
        raise ValueError("No compound carries enough training laps for a wear curve")
    model = model.with_recency(_recency(model, dataset["windows"], table, fuel_slope))

    rng = np.random.default_rng(seed)
    cells = [cell for cell in by_cell if cell[0] in train_races]
    replicates = []
    for _ in range(bootstraps):
        sample = rng.integers(0, len(cells), len(cells))
        sample_rows = [
            row for index in sample for row in cell_rows[cells[index]]
        ]
        _, coefficients = fit(sample_rows, minimum_laps=min_compound_laps)
        curve_width = 1 + len(model.knot_ages)
        block = 1 + curve_width
        warmup_offset = len(model.compounds) * block
        replicates.append(
            {
                "wear": {
                    name: coefficients[i * block + 1 : (i + 1) * block]
                    for i, name in enumerate(model.compounds)
                },
                "intercepts": {
                    name: float(coefficients[i * block])
                    for i, name in enumerate(model.compounds)
                },
                "warmup": tuple(
                    float(value)
                    for value in coefficients[
                        warmup_offset : warmup_offset + len(WARMUP_AGES)
                    ]
                ),
                "traffic": tuple(
                    float(value)
                    for value in coefficients[
                        warmup_offset + len(WARMUP_AGES) : warmup_offset
                        + len(WARMUP_AGES)
                        + len(TRAFFIC_COLUMNS)
                    ]
                ),
            }
        )
    curve_sd = {
        name: float(
            np.std([curve_value(rep["wear"][name], CURVE_SD_AGE) for rep in replicates])
        )
        for name in model.compounds
    }

    errors = defaultdict(lambda: [0.0, 0.0, 0])
    covered = defaultdict(lambda: [0, 0, 0])
    horizon_counts = defaultdict(int)
    for window in dataset["windows"]:
        if window["split"] == "train" or window["compound"] not in model.compounds:
            continue
        ages = _history(window, table)
        mu, recent = _level(model, window, ages)
        history_seconds = np.array(window["history_seconds"])
        history_basis = np.array([wear_basis(age, model.knot_ages) for age in ages])

        rep_parts = []
        if window["split"] == "test":
            for rep in replicates:
                structured = (
                    history_basis @ rep["wear"][window["compound"]]
                    + rep["intercepts"][window["compound"]]
                    + np.array([warmup_penalty(rep["warmup"], age) for age in ages])
                )
                residual = history_seconds - structured
                rep_mu = float(residual.mean())
                rep_parts.append((rep, rep_mu, float(residual[-3:].mean()) - rep_mu))
        for horizon in range(1, horizons + 1):
            target = table.get(
                (window["race_id"], window["driver"], window["cutoff_lap"] + horizon)
            )
            if target is None or target["stint"] != window["stint"]:
                continue
            actual = target["seconds"]
            point = (
                mu
                + model.recency * recent
                + model.pace(window["compound"], target["tyre_age"])
                + fuel_slope * (target["number"] - window["cutoff_lap"])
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
                        rep["wear"][window["compound"]], target["tyre_age"]
                    )
                    + rep["intercepts"][window["compound"]]
                    + warmup_penalty(rep["warmup"], target["tyre_age"])
                    for rep, rep_mu, rep_recent in rep_parts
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
            "intercepts": dict(model.intercepts),
            "warmup": list(model.warmup),
            "traffic": list(model.traffic),
            "sigma": model.sigma,
            "recency": model.recency,
            "fuel_slope": fuel_slope,
        },
        "bootstrap": {
            "replicates": bootstraps,
            "curve_sd_at_age_20": {name: round(value, 4) for name, value in curve_sd.items()},
        },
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
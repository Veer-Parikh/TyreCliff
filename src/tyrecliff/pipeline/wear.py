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

import json
import logging
import math
from collections import defaultdict
from pathlib import Path

import numpy as np

from tyrecliff.core.artifacts import atomic_write, json_text
from tyrecliff.models import cliff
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
from tyrecliff.strategy.traffic import gap_map

logger = logging.getLogger(__name__)
HORIZONS = 15
# INTERMEDIATE is not identifiable under mixed conditions: the wet stratum's lap-time
# trend is negative (track evolution dominates wear) and the dry stratum mixes
# drying-track grip evolution with wear, so a single curve absorbs a +10 s condition
# offset. Excluded until condition-aware fields exist; see docs/audits/2026-12-16.
EXCLUDED_COMPOUNDS = frozenset({"INTERMEDIATE"})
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


def _replicate_blocks(model, coefficients):
    """One bootstrap fit as prediction-ready coefficient blocks."""
    curve_width = 1 + len(model.knot_ages)
    block = 1 + curve_width
    warmup_offset = len(model.compounds) * block
    return {
        "wear": {
            name: coefficients[i * block + 1 : (i + 1) * block]
            for i, name in enumerate(model.compounds)
        },
        "intercepts": {
            name: float(coefficients[i * block]) for i, name in enumerate(model.compounds)
        },
        "warmup": tuple(
            float(value) for value in coefficients[warmup_offset : warmup_offset + len(WARMUP_AGES)]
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


def _warmup_columns(warmups, ages):
    """Warm-up penalty matrix over replicate rows and lap ages."""
    columns = np.zeros((len(warmups), len(ages)))
    for index, age in enumerate(ages):
        if age in WARMUP_AGES:
            columns[:, index] = np.array(warmups)[:, WARMUP_AGES.index(age)]
    return columns


def evaluate(
    dataset_path: Path,
    output_path: Path,
    horizons: int = HORIZONS,
    bootstraps: int = 40,
    seeds: tuple[int, ...] = (42, 43, 44),
    min_compound_laps: int = 500,
    raw_dir: Path = Path("data/raw"),
) -> dict:
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    if dataset["schema_version"] != 1:
        raise ValueError("Unsupported prepared schema")
    if horizons < 1 or bootstraps < 1 or not seeds:
        raise ValueError("Horizons, bootstraps and seeds must be positive")
    table, by_cell = _lap_tables(dataset)
    train_races = [
        race for race, split in dataset["splits"].items() if split in ("train", "validation")
    ]
    gap_maps = {race: gap_map(raw_dir, race) for race in train_races}
    fuel_slope = _fuel_slope(dataset["laps"], set(train_races))
    cell_rows = {
        cell: [
            {
                "group": cell,
                "unit": (cell[0], lap["driver"]),
                "compound": lap["compound"],
                "age": lap["tyre_age"],
                "seconds": lap["seconds"],
                **_traffic_flags(gap_maps.get(cell[0], {}), lap["driver"], lap["number"]),
            }
            for lap in laps
            if lap["compound"] not in EXCLUDED_COMPOUNDS
        ]
        for cell, laps in by_cell.items()
    }
    rows = [
        row for cell, cell_laps in cell_rows.items() if cell[0] in train_races for row in cell_laps
    ]
    model, _ = fit(rows, minimum_laps=min_compound_laps)
    if not model.compounds:
        raise ValueError("No compound carries enough training laps for a wear curve")
    model = model.with_recency(_recency(model, dataset["windows"], table, fuel_slope))

    cells = [cell for cell in by_cell if cell[0] in train_races]
    replicate_sets = []
    for seed in seeds:
        rng = np.random.default_rng(seed)
        replicates = []
        for _ in range(bootstraps):
            sample = rng.integers(0, len(cells), len(cells))
            sample_rows = [row for index in sample for row in cell_rows[cells[index]]]
            _, coefficients = fit(sample_rows, minimum_laps=min_compound_laps)
            replicates.append(_replicate_blocks(model, coefficients))
        replicate_sets.append(replicates)
    curve_sd = {
        name: float(
            np.std([curve_value(rep["wear"][name], CURVE_SD_AGE) for rep in replicate_sets[0]])
        )
        for name in model.compounds
    }

    errors = defaultdict(lambda: [0.0, 0.0, 0])
    seed_bagged = defaultdict(lambda: defaultdict(lambda: [0.0, 0]))
    conformal_residual = defaultdict(list)
    conformal_abs = defaultdict(list)
    diffs = defaultdict(dict)
    covered = defaultdict(lambda: [0, 0, 0])
    horizon_counts = defaultdict(int)
    for window in dataset["windows"]:
        if window["split"] == "train" or window["compound"] not in model.compounds:
            continue
        compound = window["compound"]
        ages = _history(window, table)
        mu, recent = _level(model, window, ages)
        history_seconds = np.array(window["history_seconds"])
        history_basis = np.array([wear_basis(age, model.knot_ages) for age in ages])
        targets = []
        for horizon in range(1, horizons + 1):
            target = table.get(
                (window["race_id"], window["driver"], window["cutoff_lap"] + horizon)
            )
            if target is None or target["stint"] != window["stint"]:
                continue
            targets.append((horizon, target))
        if not targets:
            continue
        for horizon, _ in targets:
            horizon_counts[horizon] += 1
        point = np.array(
            [
                mu
                + model.recency * recent
                + model.pace(compound, target["tyre_age"])
                + fuel_slope * (target["number"] - window["cutoff_lap"])
                for _, target in targets
            ]
        )
        target_basis = np.array([wear_basis(t["tyre_age"], model.knot_ages) for _, t in targets])
        target_ages = [t["tyre_age"] for _, t in targets]
        fuel_column = np.array(
            [fuel_slope * (t["number"] - window["cutoff_lap"]) for _, t in targets]
        )[None, :]
        for si, (seed, replicates) in enumerate(zip(seeds, replicate_sets)):
            win_diffs = np.zeros((len(seeds), horizons))
            wear = np.array([rep["wear"][compound] for rep in replicates])
            intercept = np.array([rep["intercepts"][compound] for rep in replicates])
            warmup = np.array([rep["warmup"] for rep in replicates])
            structured = wear @ history_basis.T + intercept[:, None] + _warmup_columns(warmup, ages)
            residual = history_seconds[None, :] - structured
            rep_mu = residual.mean(axis=1)
            rep_recent = residual[:, -3:].mean(axis=1) - rep_mu
            predictions = (
                rep_mu[:, None]
                + model.recency * rep_recent[:, None]
                + (target_basis @ wear.T).T
                + intercept[:, None]
                + _warmup_columns(warmup, target_ages)
                + fuel_column
            )
            bagged = predictions.mean(axis=0)
            spread = np.sqrt(predictions.var(axis=0) + model.sigma**2)
            for index, (horizon, target) in enumerate(targets):
                actual = target["seconds"]
                if window["split"] == "test":
                    seed_bagged[horizon][seed][0] += abs(bagged[index] - actual)
                    seed_bagged[horizon][seed][1] += 1
                    conformal_abs[window["split"]].append((horizon, abs(bagged[index] - actual)))
                else:
                    conformal_residual[horizon].append(abs(bagged[index] - actual))
                win_diffs[si, horizon - 1] = abs(bagged[index] - actual)
                bucket = errors[(window["split"], horizon, "wear_bagged")]
                bucket[0] += abs(bagged[index] - actual)
                bucket[1] += (bagged[index] - actual) ** 2
                bucket[2] += 1
                band = covered[window["split"]]
                band[0] += int(abs(point[index] - actual) <= Z80 * spread[index])
                band[1] += int(abs(point[index] - actual) <= Z95 * spread[index])
                band[2] += 1
        diffs[window["split"]][(window["race_id"], window["driver"], window["cutoff_lap"])] = (
            win_diffs.mean(axis=0)
        )
        for index, (horizon, target) in enumerate(targets):
            actual = target["seconds"]
            for name, forecast in (
                ("last_value", last_value(window["history_seconds"], horizon)),
                ("linear_trend", linear_trend(window["history_seconds"], horizon)),
                ("wear", float(point[index])),
            ):
                bucket = errors[(window["split"], horizon, name)]
                bucket[0] += abs(forecast - actual)
                bucket[1] += (forecast - actual) ** 2
                bucket[2] += 1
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
    quantiles = {}
    for alpha, name in ((0.80, "q80"), (0.95, "q95")):
        quantiles[name] = {}
        for horizon, residuals in sorted(conformal_residual.items()):
            values = np.asarray(residuals)
            level = min(1.0, math.ceil((len(values) + 1) * alpha) / len(values))
            quantiles[name][str(horizon)] = round(float(np.quantile(values, level)), 4)
    conformal_coverage = {}
    for split, entries in sorted(conformal_abs.items()):
        within80 = sum(1 for horizon, diff in entries if diff <= quantiles["q80"][str(horizon)])
        within95 = sum(1 for horizon, diff in entries if diff <= quantiles["q95"][str(horizon)])
        conformal_coverage[split] = {
            "n": len(entries),
            "within_80": within80,
            "within_95": within95,
            "rate_80": round(within80 / len(entries), 4) if entries else None,
            "rate_95": round(within95 / len(entries), 4) if entries else None,
        }
    detection = {}
    runs = cliff.stints_by_key(dataset["laps"])
    laps_by_key: dict = {}
    for lap in dataset["laps"]:
        laps_by_key.setdefault((lap["race_id"], lap["driver"], lap["stint"]), []).append(lap)
    for split in ("validation", "test"):
        counts = {"matched": 0, "missed": 0, "false_alarm": 0}
        for window in dataset["windows"]:
            if window["split"] != split:
                continue
            label = cliff.cliff_label(window, runs, laps_by_key)
            if label is None:
                continue
            diffs_by_horizon = diffs.get(split, {}).get(
                (window["race_id"], window["driver"], window["cutoff_lap"])
            )
            if diffs_by_horizon is None:
                continue
            flags = [
                diffs_by_horizon[horizon - 1] > quantiles["q95"].get(str(horizon), math.inf)
                for horizon in range(1, horizons)
            ]
            detected = any(flags[index] and flags[index + 1] for index in range(len(flags) - 1))
            if label == 1:
                counts["matched" if detected else "missed"] += 1
            elif detected:
                counts["false_alarm"] += 1
        matched, false_alarm, missed = (
            counts["matched"],
            counts["false_alarm"],
            counts["missed"],
        )
        precision = matched / (matched + false_alarm) if matched + false_alarm else None
        recall = matched / (matched + missed) if matched + missed else None
        detection[split] = {
            **counts,
            "precision": round(precision, 4) if precision is not None else None,
            "recall": round(recall, 4) if recall is not None else None,
            "f1": (
                round(2 * precision * recall / (precision + recall), 4)
                if precision and recall
                else None
            ),
        }
    seed_spread = {}
    for horizon, per_seed in sorted(seed_bagged.items()):
        means = [total / count for total, count in per_seed.values() if count]
        seed_spread[str(horizon)] = {
            "mae_mean": round(float(np.mean(means)), 4) if means else None,
            "mae_std": round(float(np.std(means)), 4) if means else None,
        }
    result = {
        "schema_version": 1,
        "dataset_id": dataset["dataset_id"],
        "split_id": dataset["split_id"],
        "settings": {
            "horizons": horizons,
            "bootstraps": bootstraps,
            "seeds": list(seeds),
            "train_splits": ["train", "validation"],
            "point": "bagged bootstrap mean; wear is the single full fit",
            "intervals": "conformal quantiles of pooled validation residuals",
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
        "conformal": {
            "calibration": "validation_residuals_pooled_over_seeds",
            "q80": quantiles["q80"],
            "q95": quantiles["q95"],
            "coverage": conformal_coverage,
        },
        "conformal_detection": detection,
        "seed_spread": seed_spread,
        "horizon_counts": {str(h): n for h, n in sorted(horizon_counts.items())},
        "metrics": metrics,
    }
    atomic_write(output_path, lambda path: path.write_text(json_text(result), encoding="utf-8"))
    logger.info(
        "wear_evaluated horizons=%s bootstraps=%s seeds=%s metrics=%s coverage=%s conformal=%s",
        horizons,
        bootstraps,
        list(seeds),
        len(metrics),
        result["coverage"],
        result["conformal"]["coverage"],
    )
    return result

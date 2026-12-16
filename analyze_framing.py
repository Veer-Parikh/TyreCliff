"""Compare forecast framings on the frozen test split: pooled accuracy, seed spread, paired CIs.

Reads comparison artifacts and prints a JSON summary:
- pooled test MAE/RMSE per model per framing (weighted over compounds and horizons)
- per-seed test MAE spread for the sequence models (from test_error_by_seed)
- paired bootstrap CI of the MAE difference against last value for each sequence model

Run: .venv/Scripts/python.exe analyze_framing.py [name=artifact.json ...]; without
arguments the frozen 2023-25 pair is compared.
"""

import json
import sys
from collections import defaultdict

import numpy as np

SEQUENCE_MODELS = ("torch_gru", "torch_lstm", "temporal_transformer")
BOOTSTRAPS = 2000
SEED = 42
CHUNK = 100


def pooled_metrics(path):
    artifact = json.load(open(path, encoding="utf-8"))
    acc = defaultdict(lambda: [0.0, 0.0, 0])
    for row in artifact["metrics"]:
        if row["split"] != "test":
            continue
        cell = acc[row["model"]]
        cell[0] += row["mae_seconds"] * row["n"]
        cell[1] += row["rmse_seconds"] * row["n"]
        cell[2] += row["n"]
    return {
        model: {
            "mae": round(mae / n, 4),
            "rmse": round(rmse / n, 4),
            "n": n,
        }
        for model, (mae, rmse, n) in acc.items()
    }


def seed_spread(path):
    artifact = json.load(open(path, encoding="utf-8"))
    spread = defaultdict(dict)
    for key, entry in artifact.get("test_error_by_seed", {}).items():
        model, seed = key.split(":")
        horizon_one = entry.get("1")
        if horizon_one:
            spread[model][seed] = horizon_one["mae"]
    return {
        model: {
            "mae_by_seed": values,
            "mae_range": round(max(values.values()) - min(values.values()), 4) if values else None,
        }
        for model, values in spread.items()
    }


def paired_ci(path, model, reference="last_value"):
    """Paired bootstrap CI of the test MAE difference against the reference forecaster."""
    artifact = json.load(open(path, encoding="utf-8"))
    errors = defaultdict(dict)
    for row in artifact["predictions"]:
        if row["split"] != "test":
            continue
        key = (row["race_id"], row["driver"], row["cutoff_lap"], row["horizon"])
        errors[row["model"]][key] = abs(row["predicted_seconds"] - row["actual_seconds"])
    shared = sorted(set(errors[model]) & set(errors[reference]))
    if not shared:
        return None
    model_errors = np.array([errors[model][key] for key in shared])
    reference_errors = np.array([errors[reference][key] for key in shared])
    rng = np.random.default_rng(SEED)
    differences = np.empty(BOOTSTRAPS)
    for start in range(0, BOOTSTRAPS, CHUNK):
        size = min(CHUNK, BOOTSTRAPS - start)
        indices = rng.integers(0, len(shared), size=(size, len(shared)))
        differences[start : start + size] = model_errors[indices].mean(axis=1) - reference_errors[
            indices
        ].mean(axis=1)
    low, high = np.percentile(differences, [2.5, 97.5])
    point = model_errors.mean() - reference_errors.mean()
    return {
        "n_windows": len(shared),
        "mae_difference": round(float(point), 4),
        "ci95": [round(float(low), 4), round(float(high), 4)],
    }


if __name__ == "__main__":
    pairs = [tuple(argument.partition("=")[::2]) for argument in sys.argv[1:]]
    if not pairs:
        pairs = [
            ("pace_offset", "artifacts/comparison.json"),
            ("delta", "artifacts/comparison-delta.json"),
        ]
    summary = {"framings": {}, "seed_spread": {}, "paired_ci": {}}
    for name, path in pairs:
        summary["framings"][name] = pooled_metrics(path)
        summary["seed_spread"][name] = seed_spread(path)
        summary["paired_ci"][name] = {model: paired_ci(path, model) for model in SEQUENCE_MODELS}
    sys.stdout.write(json.dumps(summary, indent=1) + "\n")

"""Fit the PyTorch models and compare them on the baseline prediction keys."""

import json
import logging
import math
from collections import Counter
from pathlib import Path

import torch

from tyrecliff.core.artifacts import atomic_write, json_text
from tyrecliff.evaluation.comparison import (
    calibrate_detection,
    compare_cliffs,
    compare_predictions,
)
from tyrecliff.features.sequence import ablation_channels
from tyrecliff.models.sequence import MODELS, SequenceForecaster, save_bundle
from tyrecliff.pipeline.baseline import MODELS as BASELINES
from tyrecliff.pipeline.baseline import validate_windows

logger = logging.getLogger(__name__)
SCRATCH_MODELS = ("scratch_rnn", "scratch_lstm")
SEEDS = (42, 43, 44)
SEED = SEEDS[0]
BATCH_SIZE = 128
LEARNING_RATE = 0.003
WIDTH = 16


def _read_predictions(path: Path, dataset: dict) -> list[dict]:
    result = json.loads(path.read_text(encoding="utf-8"))
    if result["schema_version"] != 1 or any(
        result[key] != dataset[key] for key in ("dataset_id", "split_id")
    ):
        raise ValueError(f"Prediction artifact does not match the prepared dataset: {path}")
    return result["predictions"]


def _fit(name, inputs, targets, observed, training, validation, width, epochs, scale, seed):
    """Fit one seed; the returned model carries the best-validation-epoch weights."""
    curves = []
    best_state = None
    best_rmse = math.inf
    with torch.random.fork_rng(devices=[]):
        torch.random.default_generator.manual_seed(seed)
        model = SequenceForecaster(
            name, inputs.shape[1], targets.shape[1], width, input_size=inputs.shape[2]
        )
        shuffle = torch.Generator().manual_seed(seed)
        optimizer = torch.optim.Adam(model.parameters(), lr=LEARNING_RATE)
        for epoch in range(1, epochs + 1):
            model.train()
            for batch in training[torch.randperm(len(training), generator=shuffle)].split(
                BATCH_SIZE
            ):
                optimizer.zero_grad()
                error = (model(inputs[batch]) - targets[batch])[observed[batch]]
                error.square().mean().backward()
                optimizer.step()
            model.eval()
            with torch.no_grad():
                error = (model(inputs[validation]) - targets[validation])[observed[validation]]
                rmse = error.square().mean().sqrt().item() * scale
            if not math.isfinite(rmse):
                raise ValueError(f"Nonfinite validation error from {name} at epoch {epoch}")
            if rmse < best_rmse:
                best_rmse = rmse
                best_state = {key: value.clone() for key, value in model.state_dict().items()}
            curves.append(
                {"model": name, "epoch": epoch, "validation_rmse_seconds": rmse, "seed": seed}
            )
            logger.info("sequence_epoch model=%s epoch=%s validation_rmse=%s", name, epoch, rmse)
    if best_state is not None:
        model.load_state_dict(best_state)
    return model, curves


def _seed_errors(indices, windows, forecasts, horizon):
    """Per-horizon test-split MAE/RMSE of one seed's forecasts, in seconds."""
    out = {}
    for lead in range(1, horizon + 1):
        rows = [
            (float(windows[i]["target_seconds"][lead - 1]), float(forecasts[pos, lead - 1]))
            for pos, i in enumerate(indices)
            if windows[i]["split"] == "test" and len(windows[i]["target_seconds"]) >= lead
        ]
        if not rows:
            continue
        errors = [predicted - actual for actual, predicted in rows]
        mae = sum(abs(error) for error in errors) / len(errors)
        rmse = math.sqrt(sum(error * error for error in errors) / len(errors))
        out[str(lead)] = {"mae": round(mae, 4), "rmse": round(rmse, 4), "n": len(rows)}
    return out


def run(
    dataset_path: Path,
    baseline_path: Path,
    scratch_path: Path,
    output: Path,
    epochs: int,
    *,
    ablations: bool = False,
    target_mode: str = "pace_offset",
) -> dict:
    if epochs < 1:
        raise ValueError("Epoch count must be positive")
    if target_mode not in ("pace_offset", "delta"):
        raise ValueError("Target mode must be pace_offset or delta")
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    if dataset["schema_version"] != 1:
        raise ValueError("Unsupported prepared schema")
    validate_windows(dataset)
    predictions = _read_predictions(baseline_path, dataset)
    predictions.extend(_read_predictions(scratch_path, dataset))
    compare_predictions(dataset, predictions, BASELINES + SCRATCH_MODELS)

    windows = [window for window in dataset["windows"] if window["target_seconds"]]
    train = torch.tensor([w["split"] == "train" for w in windows], dtype=torch.bool)
    validation = torch.tensor([w["split"] == "validation" for w in windows], dtype=torch.bool)
    if not train.any() or not validation.any() or not (~(train | validation)).any():
        raise ValueError("Labeled windows are required in all three partitions")
    if target_mode == "delta":
        history = torch.tensor(
            [
                [seconds - window["history_seconds"][-1] for seconds in window["history_seconds"]]
                for window in windows
            ],
            dtype=torch.float64,
        )
        offsets = torch.tensor(
            [window["history_seconds"][-1] for window in windows], dtype=torch.float64
        )
    else:
        history = torch.tensor([w["history_residuals"] for w in windows], dtype=torch.float64)
        offsets = torch.tensor([w["pace_offset"] for w in windows], dtype=torch.float64)
    center = history[train].mean().item()
    scale = history[train].std(correction=0).item() or 1.0
    inputs = ((history - center) / scale).unsqueeze(-1).float()
    horizon = dataset["settings"]["horizon"]
    targets = torch.zeros((len(windows), horizon))
    observed = torch.zeros_like(targets, dtype=torch.bool)
    for index, window in enumerate(windows):
        actual = torch.tensor(window["target_seconds"], dtype=torch.float64)
        targets[index, : len(actual)] = (actual - offsets[index] - center) / scale
        observed[index, : len(actual)] = True
    for partition in (train, validation, ~(train | validation)):
        if not observed[partition].any(dim=0).all():
            raise ValueError("Each horizon needs labeled windows in all three partitions")

    training = train.nonzero(as_tuple=True)[0]
    scoring = (~train).nonzero(as_tuple=True)[0]
    stint_counts = Counter((lap["race_id"], lap["driver"], lap["stint"]) for lap in dataset["laps"])
    validation_stints = {
        index: stint_counts[w["race_id"], w["driver"], w["stint"]]
        for index, w in enumerate(windows)
        if w["split"] == "validation"
    }
    longest = max(validation_stints.values())
    long_indices = torch.tensor(
        [index for index, length in validation_stints.items() if length == longest]
    )
    curves = []
    ablation_curves = []
    gradients = []
    fitted = {}
    covariates, covariate_info = ablation_channels(windows, train) if ablations else ({}, {})
    if covariate_info.get("track_temperature", {}).get("status") == "skipped":
        logger.warning("track_temperature_ablation_skipped %s", covariate_info["track_temperature"])
    variants = []
    if ablations:
        if inputs.shape[1] > 1:
            variants.append(("shorter_history", inputs[:, -(inputs.shape[1] // 2) :], WIDTH))
        variants.append(("narrower_hidden", inputs, WIDTH // 2))
        variants.extend(
            (name, torch.cat((inputs, channel), dim=-1), WIDTH)
            for name, channel in covariates.items()
        )
    per_seed_errors: dict = {}
    for name in MODELS:
        ensemble_forecasts = None
        for seed in SEEDS:
            model, curve = _fit(
                name, inputs, targets, observed, training, validation, WIDTH, epochs, scale, seed
            )
            curves.extend(curve)
            if seed == SEEDS[0]:
                fitted[name] = model
            with torch.no_grad():
                forecasts = torch.cat(
                    [
                        model(inputs[batch]).double() * scale + center + offsets[batch, None]
                        for batch in scoring.split(BATCH_SIZE)
                    ]
                )
            ensemble_forecasts = (
                forecasts if ensemble_forecasts is None else ensemble_forecasts + forecasts
            )
            per_seed_errors[f"{name}:{seed}"] = _seed_errors(
                scoring.tolist(), windows, forecasts, horizon
            )
        ensemble_forecasts = ensemble_forecasts / len(SEEDS)
        for index, forecast in zip(scoring.tolist(), ensemble_forecasts.tolist(), strict=True):
            window = windows[index]
            for lead, actual in enumerate(window["target_seconds"], start=1):
                predictions.append(
                    {
                        **{
                            key: window[key]
                            for key in (
                                "race_id",
                                "driver",
                                "cutoff_lap",
                                "split",
                                "compound",
                            )
                        },
                        "model": name,
                        "horizon": lead,
                        "actual_seconds": actual,
                        "predicted_seconds": forecast[lead - 1],
                    }
                )
        model = fitted[name]
        gradient_sum = torch.zeros(inputs.shape[1])
        for batch in long_indices.split(BATCH_SIZE):
            history_batch = inputs[batch].detach().requires_grad_()
            (gradient,) = torch.autograd.grad(model(history_batch)[:, 0].sum(), history_batch)
            gradient_sum += gradient.abs().sum(dim=(0, 2))
        if not gradient_sum.isfinite().all():
            raise ValueError(f"Nonfinite input gradients from {name}")
        gradients.append(
            {
                "model": name,
                "split": "validation",
                "stint_laps": longest,
                "n": len(long_indices),
                "lap_offsets": list(range(1 - inputs.shape[1], 1)),
                "mean_absolute_gradient": (gradient_sum / len(long_indices)).tolist(),
            }
        )
        for variant, variant_inputs, width in variants:
            for seed in SEEDS:
                _, variant_curve = _fit(
                    name,
                    variant_inputs,
                    targets,
                    observed,
                    training,
                    validation,
                    width,
                    epochs,
                    scale,
                    seed,
                )
                ablation_curves.extend(
                    {**row, "variant": variant, "history": variant_inputs.shape[1], "width": width}
                    for row in variant_curve
                )

    weights_path = output.with_name(output.stem + "-weights.pt")
    save_bundle(weights_path, fitted, inputs.shape[1], targets.shape[1], WIDTH, inputs.shape[2])
    names = BASELINES + SCRATCH_MODELS + MODELS
    result = {
        "schema_version": 1,
        "dataset_id": dataset["dataset_id"],
        "split_id": dataset["split_id"],
        "torch_version": torch.__version__,
        "settings": {
            "seeds": list(SEEDS),
            "width": WIDTH,
            "batch_size": BATCH_SIZE,
            "epochs": epochs,
            "optimizer": "Adam",
            "learning_rate": LEARNING_RATE,
            "input": "delta_history" if target_mode == "delta" else "history_residuals",
            "target_mode": target_mode,
            "epoch_selection": "best_validation_rmse",
            "prediction_ensemble": "seed_mean",
            "baseline_artifact": str(baseline_path),
            "scratch_artifact": str(scratch_path),
            "weights": str(weights_path),
        },
        "normalization": {"center": center, "scale": scale},
        "curves": curves,
        "ablation_curves": ablation_curves,
        "ablation_covariates": covariate_info,
        "input_gradients": gradients,
        "test_error_by_seed": per_seed_errors,
        "metrics": compare_predictions(dataset, predictions, names),
        "cliffs": compare_cliffs(dataset, predictions, names),
        "detection_calibrated": calibrate_detection(dataset, predictions, names),
        "predictions": predictions,
    }
    atomic_write(output, lambda path: path.write_text(json_text(result), encoding="utf-8"))
    logger.info(
        "comparison_finished models=%s predictions=%s output=%s",
        len(names),
        len(predictions),
        output,
    )
    return result

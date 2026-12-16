"""Train scratch recurrent forecasters on the prepared chronological split."""

import json
import logging
from dataclasses import fields
from importlib.metadata import version
from pathlib import Path

import numpy as np

from tyrecliff.core.artifacts import atomic_write, json_text
from tyrecliff.models.recurrent import Recurrent, Weights, save_scratch
from tyrecliff.pipeline.baseline import validate_windows

logger = logging.getLogger(__name__)
SETTINGS = {"seed": 42, "hidden_size": 16, "batch_size": 128, "learning_rate": 0.01}


def train(
    dataset_path: Path, output_path: Path, epochs: int, target_mode: str = "pace_offset"
) -> dict:
    if epochs < 1:
        raise ValueError("Epoch count must be positive")
    if target_mode not in ("pace_offset", "delta"):
        raise ValueError("Target mode must be pace_offset or delta")
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    if dataset["schema_version"] != 1:
        raise ValueError("Unsupported prepared schema")
    validate_windows(dataset)
    windows = [window for window in dataset["windows"] if window["target_seconds"]]
    # Delta framing regresses lap times against the last observed lap, mirroring
    # baseline --target-mode delta; the offset carries the level back at scoring.
    if target_mode == "delta":
        inputs = np.array(
            [
                [seconds - window["history_seconds"][-1] for seconds in window["history_seconds"]]
                for window in windows
            ],
            dtype=float,
        )
        offsets = np.array([window["history_seconds"][-1] for window in windows], dtype=float)
    else:
        inputs = np.array([window["history_residuals"] for window in windows], dtype=float)
        offsets = np.array([window["pace_offset"] for window in windows], dtype=float)
    partitions = np.array([window["split"] for window in windows])
    training = np.flatnonzero(partitions == "train")
    validation = np.flatnonzero(partitions == "validation")
    if not len(training) or not len(validation) or not np.any(partitions == "test"):
        raise ValueError("Labeled windows are required in all three partitions")
    center = float(inputs[training].mean())
    scale = float(inputs[training].std()) or 1.0
    inputs = ((inputs - center) / scale)[..., None]
    horizon = dataset["settings"]["horizon"]
    targets = np.zeros((len(windows), horizon))
    observed = np.zeros_like(targets, dtype=bool)
    for index, window in enumerate(windows):
        actual = np.asarray(window["target_seconds"])
        targets[index, : len(actual)] = (actual - offsets[index] - center) / scale
        observed[index, : len(actual)] = True
    if not all(
        observed[partitions == split].any(axis=0).all() for split in ("train", "validation", "test")
    ):
        raise ValueError("Each horizon needs labeled windows in all three partitions")

    curves = []
    predictions = []
    entries = {}
    for name in ("scratch_rnn", "scratch_lstm"):
        rng = np.random.default_rng(SETTINGS["seed"])
        hidden_size = SETTINGS["hidden_size"]
        model = Recurrent(1, hidden_size, lstm=name == "scratch_lstm", seed=SETTINGS["seed"])
        head = rng.normal(scale=hidden_size**-0.5, size=(hidden_size, horizon))
        bias = np.zeros(horizon)
        for epoch in range(1, epochs + 1):
            order = rng.permutation(training)
            for start in range(0, len(order), SETTINGS["batch_size"]):
                batch = order[start : start + SETTINGS["batch_size"]]
                trace = model.forward(inputs[batch])
                last_hidden = trace.output[:, -1]
                error = (last_hidden @ head + bias - targets[batch]) * observed[batch]
                head_grad = 2 * error / observed[batch].sum()
                output_grad = np.zeros_like(trace.output)
                output_grad[:, -1] = head_grad @ head.T
                gradients = model.backward(trace, output_grad)
                rate = SETTINGS["learning_rate"]
                head -= rate * (last_hidden.T @ head_grad)
                bias -= rate * head_grad.sum(axis=0)
                for field in fields(Weights):
                    getattr(model.weights, field.name)[:] -= rate * getattr(
                        gradients.weights, field.name
                    )
            curve = {"model": name, "epoch": epoch}
            for split, indices in (("train", training), ("validation", validation)):
                estimates = model.forward(inputs[indices]).output[:, -1] @ head + bias
                error = (estimates - targets[indices])[observed[indices]]
                curve[f"{split}_rmse_seconds"] = float(np.sqrt(np.mean(error**2)) * scale)
            curves.append(curve)
            logger.info(
                "recurrent_epoch model=%s epoch=%s train_rmse=%s validation_rmse=%s",
                name,
                epoch,
                curve["train_rmse_seconds"],
                curve["validation_rmse_seconds"],
            )
        scoring = np.flatnonzero(partitions != "train")
        estimates = model.forward(inputs[scoring]).output[:, -1] @ head + bias
        forecasts = estimates * scale + center + offsets[scoring, None]
        if not np.isfinite(forecasts).all():
            raise ValueError(f"Nonfinite predictions from {name}")
        for index, forecast in zip(scoring, forecasts, strict=True):
            window = windows[index]
            for lead, actual in enumerate(window["target_seconds"], start=1):
                predictions.append(
                    {
                        **{
                            key: window[key]
                            for key in ("race_id", "driver", "cutoff_lap", "split", "compound")
                        },
                        "model": name,
                        "horizon": lead,
                        "actual_seconds": actual,
                        "predicted_seconds": float(forecast[lead - 1]),
                    }
                )
        entries[name] = (model, head, bias)
    weights_path = output_path.with_name(output_path.stem + "-weights.npz")
    save_scratch(
        weights_path,
        entries,
        {
            "center": center,
            "scale": scale,
            "hidden_size": SETTINGS["hidden_size"],
            "seed": SETTINGS["seed"],
        },
    )
    result = {
        "schema_version": 1,
        "dataset_id": dataset["dataset_id"],
        "split_id": dataset["split_id"],
        "numpy_version": version("numpy"),
        "settings": {
            **SETTINGS,
            "epochs": epochs,
            "input": "history_residuals",
            "target_mode": target_mode,
        },
        "normalization": {"center": center, "scale": scale},
        "curves": curves,
        "predictions": predictions,
        "weights": str(weights_path),
    }
    atomic_write(output_path, lambda path: path.write_text(json_text(result), encoding="utf-8"))
    logger.info("recurrent_finished predictions=%s output=%s", len(predictions), output_path)
    return result

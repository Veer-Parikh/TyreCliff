"""Fit a logistic cliff-risk model and check its calibration on held-out splits."""

import json
import logging
from pathlib import Path

import numpy as np

from tyrecliff.core.artifacts import atomic_write, json_text
from tyrecliff.features.windows import CLIFF_SECONDS
from tyrecliff.models import cliff

logger = logging.getLogger(__name__)
SPLITS = ("validation", "test")
TRAIN_SPLITS = ("train",) + SPLITS


def _labeled(dataset: dict) -> tuple:
    laps = dataset["laps"]
    scheduled: dict = {}
    laps_by_key: dict = {}
    for lap in laps:
        scheduled[lap["race_id"]] = max(scheduled.get(lap["race_id"], 0), lap["number"])
        laps_by_key.setdefault((lap["race_id"], lap["driver"], lap["stint"]), []).append(lap)
    runs = cliff.stints_by_key(laps)
    windows = [window for window in dataset["windows"] if window["split"] in TRAIN_SPLITS]
    labels = [cliff.cliff_label(window, runs, laps_by_key) for window in windows]
    keep = [index for index, label in enumerate(labels) if label is not None]
    return [windows[index] for index in keep], [labels[index] for index in keep], scheduled


def _plot(rows: list[dict], path: Path) -> None:
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    figure = Figure(figsize=(4.5, 4.5), dpi=150)
    FigureCanvasAgg(figure)
    axes = figure.add_subplot(111)
    axes.plot([0, 1], [0, 1], color="#8b98a9", linewidth=1)
    for row in rows:
        if row["n"] and row["predicted"] is not None:
            axes.scatter(
                [row["predicted"]],
                [row["observed"]],
                s=max(20, row["n"] / 20),
                color="#e10600",
            )
    axes.set_xlabel("predicted probability")
    axes.set_ylabel("observed frequency")
    axes.set_xlim(0, 1)
    axes.set_ylim(0, 1)
    figure.tight_layout()
    figure.savefig(path)


def run(dataset_path: Path, output_path: Path, plot_path: Path | None = None) -> dict:
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    if dataset["schema_version"] != 1:
        raise ValueError("Unsupported prepared schema")
    windows, labels, scheduled = _labeled(dataset)
    if len(windows) < 100:
        raise ValueError("Not enough labeled windows to fit cliff risk")
    y = np.asarray(labels, dtype=int)
    x, names = cliff.design(windows, scheduled)
    splits = [window["split"] for window in windows]
    train = np.asarray([split == "train" for split in splits])
    if len(set(y[train].tolist())) < 2:
        raise ValueError("Training split needs both cliff classes")
    xs, _, _ = cliff.standardize(x, x[train])
    model = cliff.fit_gbm(xs[train], y[train])
    validation = np.asarray([split == "validation" for split in splits])
    validation_raw = model.predict_proba(xs[validation])[:, 1]
    calibrator = cliff.fit_calibration(validation_raw, y[validation])
    threshold = cliff.select_threshold(validation_raw, y[validation])
    result_splits = {}
    for name in SPLITS:
        mask = np.asarray([split == name for split in splits])
        if not mask.any():
            continue
        raw = validation_raw if name == "validation" else model.predict_proba(xs[mask])[:, 1]
        calibrated = cliff.apply_calibration(calibrator, raw)
        result_splits[name] = {
            "n": int(mask.sum()),
            "positives": int(y[mask].sum()),
            "raw": cliff.metrics(raw, y[mask]),
            "calibrated": cliff.metrics(calibrated, y[mask]),
            "calibrated_at_threshold": cliff.metrics(calibrated, y[mask], threshold=threshold),
            "reliability": cliff.reliability(calibrated, y[mask]),
        }
    if plot_path is not None and "test" in result_splits:
        _plot(result_splits["test"]["reliability"], plot_path)
    result = {
        "schema_version": 1,
        "dataset_id": dataset["dataset_id"],
        "split_id": dataset["split_id"],
        "settings": {
            "horizon_laps": cliff.HORIZON,
            "threshold_seconds": CLIFF_SECONDS,
            "recovery_seconds": cliff.RECOVERY_SECONDS,
            "recovery_window": cliff.RECOVERY_WINDOW,
            "features": names,
            "model": "gradient_boosting",
            "threshold": round(threshold, 4),
            "calibration": "isotonic_fit_on_validation",
            "bins": cliff.BINS,
        },
        "counts": {
            "labeled": int(len(y)),
            "positives": int(y.sum()),
            **{
                name: int(sum(1 for split in splits if split == name))
                for name in ("train", "validation", "test")
            },
        },
        "splits": result_splits,
        "plot": str(plot_path) if plot_path is not None else None,
    }
    atomic_write(output_path, lambda path: path.write_text(json_text(result), encoding="utf-8"))
    logger.info(
        "cliff_probability labeled=%s positives=%s",
        len(y),
        int(y.sum()),
    )
    return result

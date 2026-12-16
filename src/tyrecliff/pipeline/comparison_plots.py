"""Render Phase 5 diagnostics from a saved comparison artifact."""

import json
import logging
from collections import defaultdict
from pathlib import Path
from statistics import stdev

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

from tyrecliff.core.artifacts import atomic_write

logger = logging.getLogger(__name__)

MODEL_LABELS = {
    "torch_gru": "GRU",
    "torch_lstm": "LSTM",
    "temporal_transformer": "Temporal Transformer",
}
VARIANT_LABELS = {
    "reference": "Residual history",
    "shorter_history": "Shorter history",
    "narrower_hidden": "Narrower hidden state",
    "track_temperature": "Add track temperature",
    "fuel_proxy": "Add fuel proxy",
}


def render(comparison: Path, output_dir: Path) -> list[Path]:
    result = json.loads(comparison.read_text(encoding="utf-8"))
    if (
        result.get("schema_version") != 1
        or not result.get("curves")
        or not result.get("input_gradients")
    ):
        raise ValueError(
            "Expected a comparison artifact with validation curves and input gradients"
        )

    raw = defaultdict(lambda: defaultdict(list))
    for row in result["curves"] + result.get("ablation_curves", []):
        raw[row["model"], row.get("variant", "reference")][row["epoch"]].append(
            row["validation_rmse_seconds"]
        )
    series = {
        key: sorted(
            (epoch, sum(values) / len(values), stdev(values) if len(values) > 1 else 0.0)
            for epoch, values in epochs.items()
        )
        for key, epochs in raw.items()
    }
    models = list(dict.fromkeys(model for model, _ in series))
    learning = Figure(figsize=(5 * len(models), 4), layout="constrained")
    FigureCanvasAgg(learning)
    last_epoch = max(point[0] for points in series.values() for point in points)
    for model, axis in zip(
        models, learning.subplots(1, len(models), squeeze=False)[0], strict=True
    ):
        for variant, label in VARIANT_LABELS.items():
            points = series.get((model, variant))
            if points:
                epochs, mean, spread = zip(*points, strict=True)
                axis.plot(epochs, mean, marker=".", label=label)
                axis.fill_between(
                    epochs,
                    [value - deviation for value, deviation in zip(mean, spread)],
                    [value + deviation for value, deviation in zip(mean, spread)],
                    alpha=0.2,
                )
        axis.set(title=MODEL_LABELS.get(model, model), xlabel="Epoch", ylabel="Validation RMSE (s)")
        if last_epoch == 1:
            axis.set_xticks([1])
        else:
            axis.xaxis.set_major_locator(MaxNLocator(integer=True))
        axis.grid(alpha=0.25)
        axis.legend(fontsize="small")
    weather = result.get("ablation_covariates", {}).get("track_temperature", {})
    title = "Validation learning curves"
    if weather.get("status") == "skipped":
        title += " · Track temperature unavailable"
    learning.suptitle(title)

    gradients = Figure(figsize=(8, 4.5), layout="constrained")
    FigureCanvasAgg(gradients)
    axis = gradients.subplots()
    for row in result["input_gradients"]:
        model = row["model"]
        label = f"{MODEL_LABELS.get(model, model)} · {row['stint_laps']} laps, n={row['n']}"
        axis.plot(row["lap_offsets"], row["mean_absolute_gradient"], marker="o", label=label)
    axis.set(
        title="Next-lap forecast sensitivity on longest validation stints",
        xlabel="Lap offset from cutoff",
        ylabel="Mean absolute input gradient (s/s)",
    )
    axis.xaxis.set_major_locator(MaxNLocator(integer=True))
    axis.grid(alpha=0.25)
    axis.legend(fontsize="small")

    paths = []
    for filename, figure in (
        ("validation-curves.png", learning),
        ("input-gradients.png", gradients),
    ):
        path = output_dir / filename
        atomic_write(path, lambda temporary: figure.savefig(temporary, format="png", dpi=150))
        logger.info("comparison_plot_written path=%s", path)
        paths.append(path)
    return paths

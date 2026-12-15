"""Pure data preparation and Plotly figures for the frontend pages.

Preparation functions take plain artifacts and return DataFrames or series;
figure functions take prepared data and return Plotly figures. Both are unit
testable without a Streamlit runtime.
"""

from collections import Counter

import pandas as pd
import plotly.graph_objects as go

from tyrecliff.prep.laps import prepare_lap
from tyrecliff.prep.weather import temperatures_at_lap_ends

COMPOUNDS = ("SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET")


def race_lap_frame(snapshot: dict) -> pd.DataFrame:
    """Eligibility, pit marks and lap-end track temperatures for one race."""
    rows = snapshot["laps"]
    temperatures = temperatures_at_lap_ends(rows, snapshot["weather"])
    records = []
    for row, temperature in zip(rows, temperatures, strict=True):
        lap = prepare_lap(row)
        records.append(
            {
                "driver": lap.driver,
                "lap": lap.number,
                "seconds": lap.seconds,
                "compound": lap.compound,
                "stint": lap.stint,
                "tyre_age": lap.tyre_age,
                "pit": "pit_in" in lap.exclusions or "pit_out" in lap.exclusions,
                "caution": "non_green_or_unknown" in lap.exclusions,
                "excluded": bool(lap.exclusions),
                "track_temp": temperature,
            }
        )
    return pd.DataFrame(records).sort_values(["driver", "lap"]).reset_index(drop=True)


def lap_chart(frame: pd.DataFrame, driver: str, cliff_laps: list[int]) -> go.Figure:
    """Lap times by compound with pit/caution marks and observed cliff cutoffs."""
    driver_frame = frame[frame["driver"] == driver]
    figure = go.Figure()
    eligible = driver_frame[~driver_frame["excluded"] & driver_frame["seconds"].notna()]
    for compound in COMPOUNDS:
        subset = eligible[eligible["compound"] == compound]
        if subset.empty:
            continue
        figure.add_trace(
            go.Scatter(
                x=subset["lap"],
                y=subset["seconds"],
                mode="markers",
                name=compound,
                marker={"size": 7},
                hovertemplate=f"{compound} lap %{{x}}: %{{y:.2f}} s<extra></extra>",
            )
        )
    for kind, mask, color, symbol in (
        ("Pit lap", driver_frame["pit"], "#e69f00", "x"),
        ("Caution lap", driver_frame["caution"] & ~driver_frame["pit"], "#f0e442", "x"),
        (
            "Other excluded",
            driver_frame["excluded"] & ~driver_frame["pit"] & ~driver_frame["caution"],
            "#999999",
            "x",
        ),
    ):
        subset = driver_frame[mask]
        if not subset.empty:
            figure.add_trace(
                go.Scatter(
                    x=subset["lap"],
                    y=subset["seconds"],
                    mode="markers",
                    name=kind,
                    marker={"size": 9, "color": color, "symbol": symbol},
                    hovertemplate=f"{kind} lap %{{x}}<extra></extra>",
                )
            )
    for cutoff in sorted(set(cliff_laps)):
        figure.add_vline(x=cutoff, line_dash="dash", line_color="#d62728", opacity=0.6)
    temperature = driver_frame[driver_frame["track_temp"].notna()]
    if not temperature.empty:
        figure.add_trace(
            go.Scatter(
                x=temperature["lap"],
                y=temperature["track_temp"],
                mode="lines",
                name="Track temp (°C)",
                line={"color": "#aaaaaa", "width": 1},
                yaxis="y2",
                hovertemplate="Track temp %{{y:.1f}} °C<extra></extra>",
            )
        )
    figure.update_layout(
        xaxis={"title": "Lap"},
        yaxis={"title": "Lap time (s)"},
        yaxis2={
            "title": "Track temp (°C)",
            "overlaying": "y",
            "side": "right",
            "showgrid": False,
        },
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02},
        margin={"t": 30},
    )
    if cliff_laps:
        figure.add_annotation(
            x=sorted(set(cliff_laps))[0],
            yref="paper",
            y=1.06,
            text="dashed line = observed cliff cutoff",
            showarrow=False,
            font={"size": 10, "color": "#d62728"},
        )
    return figure


def model_accuracy_table(comparison: dict, split: str) -> pd.DataFrame:
    """Weighted MAE/RMSE per model over compound x horizon rows."""
    totals: dict[str, list[float]] = {}
    for row in comparison["metrics"]:
        if row["split"] != split or row["stint_laps"] is not None:
            continue
        acc = totals.setdefault(row["model"], [0.0, 0.0, 0])
        acc[0] += row["mae_seconds"] * row["n"]
        acc[1] += row["rmse_seconds"] ** 2 * row["n"]
        acc[2] += row["n"]
    frame = pd.DataFrame(
        [
            {"model": model, "windows": int(n), "MAE (s)": mae / n, "RMSE (s)": (se / n) ** 0.5}
            for model, (mae, se, n) in totals.items()
        ]
    )
    return frame.sort_values("MAE (s)").reset_index(drop=True)


def stint_bucket_table(comparison: dict, dataset: dict, split: str) -> pd.DataFrame:
    """Errors bucketed by stint length around the split's median stint.

    The boundary comes from the split's own stint sizes; errors pool all
    horizons, matching the published report.
    """
    stint_sizes = Counter()
    for lap in dataset["laps"]:
        if dataset["splits"].get(lap["race_id"]) == split:
            stint_sizes[(lap["race_id"], lap["driver"], lap["stint"])] += 1
    median = _median(sorted(stint_sizes.values()))
    buckets: dict[tuple[str, str], list] = {}
    for row in comparison["metrics"]:
        if row["split"] != split or row["stint_laps"] is None:
            continue
        bucket = "short" if row["stint_laps"] <= median else "long"
        acc = buckets.setdefault((row["model"], bucket), [0.0, 0.0, 0])
        acc[0] += row["mae_seconds"] * row["n"]
        acc[1] += row["rmse_seconds"] ** 2 * row["n"]
        acc[2] += row["n"]
    frame = pd.DataFrame(
        [
            {
                "model": model,
                "bucket": bucket,
                "windows": int(n),
                "MAE (s)": mae / n,
                "RMSE (s)": (se / n) ** 0.5,
            }
            for (model, bucket), (mae, se, n) in buckets.items()
        ]
    )
    frame["median_stint"] = median
    return frame.sort_values(["bucket", "MAE (s)"]).reset_index(drop=True)


def _median(values: list[int]) -> float:
    if not values:
        return 0.0
    middle = len(values) // 2
    if len(values) % 2:
        return float(values[middle])
    return (values[middle - 1] + values[middle]) / 2


def cliff_table(comparison: dict, split: str) -> pd.DataFrame:
    """Cliff classification per model, summed over compounds."""
    totals: dict[str, Counter] = {}
    onset: dict[str, list[tuple[float, int]]] = {}
    for row in comparison["cliffs"]:
        if row["split"] != split:
            continue
        counter = totals.setdefault(row["model"], Counter())
        for key in ("observed", "matched", "missed", "false_alarm", "censored"):
            counter[key] += row[key]
        if row["onset_mae_laps"] is not None and row["matched"]:
            onset.setdefault(row["model"], []).append((row["onset_mae_laps"], row["matched"]))
    frame = pd.DataFrame(
        [
            {
                "model": model,
                "observed": counter["observed"],
                "matched": counter["matched"],
                "missed": counter["missed"],
                "false alarms": counter["false_alarm"],
                "onset MAE (laps)": (
                    sum(value * n for value, n in pairs) / sum(n for _, n in pairs)
                    if (pairs := onset.get(model))
                    else None
                ),
            }
            for model, counter in totals.items()
        ]
    )
    return frame.sort_values("false alarms").reset_index(drop=True)


def ablation_table(curves: list[dict], ablation_curves: list[dict]) -> pd.DataFrame:
    """Final-epoch validation RMSE per model and variant."""
    finals: dict[tuple[str, str], int] = {}
    for row in curves + ablation_curves:
        key = (row["model"], row.get("variant", "base"))
        finals[key] = max(finals.get(key, 0), row["epoch"])
    latest: dict[tuple[str, str], float] = {}
    for row in curves + ablation_curves:
        key = (row["model"], row.get("variant", "base"))
        if row["epoch"] == finals[key]:
            latest[key] = row["validation_rmse_seconds"]
    models = sorted({model for model, _ in latest})
    variants = sorted({variant for _, variant in latest})
    return pd.DataFrame(
        [
            {"variant": variant, **{model: latest.get((model, variant)) for model in models}}
            for variant in variants
        ]
    )


def curve_frame(rows: list[dict]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "model": row["model"],
                "variant": row.get("variant", "base"),
                "epoch": row["epoch"],
                "rmse": row["validation_rmse_seconds"],
            }
            for row in rows
        ]
    )


def curve_chart(curves: pd.DataFrame, models: list[str], variant: str) -> go.Figure:
    figure = go.Figure()
    subset = curves[(curves["variant"] == variant) & (curves["model"].isin(models))]
    for model in models:
        trace = subset[subset["model"] == model].sort_values("epoch")
        if trace.empty:
            continue
        figure.add_trace(
            go.Scatter(x=trace["epoch"], y=trace["rmse"], mode="lines+markers", name=model)
        )
    figure.update_layout(
        xaxis={"title": "Epoch"},
        yaxis={"title": "Validation RMSE (s)"},
        legend={"orientation": "h", "y": 1.08},
        margin={"t": 30},
    )
    return figure


def ablation_chart(table: pd.DataFrame) -> go.Figure:
    figure = go.Figure()
    variants = table["variant"].tolist()
    models = [column for column in table.columns if column != "variant"]
    for model in models:
        figure.add_trace(go.Bar(x=variants, y=table[model], name=model))
    figure.update_layout(
        barmode="group",
        xaxis={"title": "Variant"},
        yaxis={"title": "Final validation RMSE (s)"},
        legend={"orientation": "h", "y": 1.08},
        margin={"t": 30},
    )
    return figure


def gradient_chart(gradients: list[dict]) -> go.Figure:
    figure = go.Figure()
    for row in gradients:
        figure.add_trace(
            go.Scatter(
                x=row["lap_offsets"],
                y=row["mean_absolute_gradient"],
                mode="lines+markers",
                name=f"{row['model']} (stint {row['stint_laps']}, n={row['n']})",
            )
        )
    figure.update_layout(
        xaxis={"title": "Lap offset from cutoff (0 = most recent)"},
        yaxis={"title": "Mean |d(pred)/d(input)|"},
        legend={"orientation": "h", "y": 1.08},
        margin={"t": 30},
    )
    return figure


def stop_curve_chart(
    stops: list[tuple[int, float]],
    stay_out: float,
    recorded: int | None,
    best: tuple[int, float] | None,
) -> go.Figure:
    """One-stop totals by pit-in lap against the stay-out line."""
    figure = go.Figure()
    figure.add_hline(y=stay_out, line_dash="dot", line_color="#666666", name="Stay out")
    if stops:
        laps, totals = zip(*stops, strict=True)
        figure.add_trace(go.Scatter(x=laps, y=totals, mode="lines+markers", name="One stop at lap"))
    if best is not None:
        figure.add_trace(
            go.Scatter(
                x=[best[0]],
                y=[best[1]],
                mode="markers",
                marker={"size": 13, "color": "#2ca02c", "symbol": "star"},
                name="Best stop",
            )
        )
    if recorded is not None:
        figure.add_vline(x=recorded, line_dash="dash", line_color="#d62728")
        figure.add_trace(
            go.Scatter(
                x=[recorded],
                y=[None],
                mode="markers",
                marker={"symbol": "line-ns-open", "size": 14, "color": "#d62728"},
                name="Recorded stop",
            )
        )
    figure.update_layout(
        xaxis={"title": "Pit-in lap"},
        yaxis={"title": "Remaining race time (s)"},
        legend={"orientation": "h", "y": 1.08},
        margin={"t": 30},
    )
    return figure


def loss_sweep_chart(
    losses: list[float], stay_out: float, best_totals: list[float | None], crossover: float | None
) -> go.Figure:
    """Best one-stop total against the flat stay-out line across pit losses."""
    figure = go.Figure()
    figure.add_trace(
        go.Scatter(x=losses, y=[stay_out] * len(losses), mode="lines", name="Stay out")
    )
    figure.add_trace(
        go.Scatter(x=losses, y=best_totals, mode="lines+markers", name="Best one stop")
    )
    if crossover is not None:
        figure.add_vline(x=crossover, line_dash="dash", line_color="#d62728")
        figure.add_annotation(
            x=crossover,
            yref="paper",
            y=1.05,
            text=f"break-even ≈ {crossover:.1f} s",
            showarrow=False,
            font={"size": 11, "color": "#d62728"},
        )
    figure.update_layout(
        xaxis={"title": "Pit loss (s)"},
        yaxis={"title": "Remaining race time (s)"},
        legend={"orientation": "h", "y": 1.08},
        margin={"t": 30},
    )
    return figure


def prediction_chart(
    history: list[float],
    targets: list[float],
    predictions: dict[str, list[float]],
) -> go.Figure:
    """History, actual targets and per-model forecasts on one lap axis."""
    figure = go.Figure()
    history_x = list(range(-len(history) + 1, 1))
    figure.add_trace(
        go.Scatter(
            x=history_x,
            y=history,
            mode="lines+markers",
            name="History (observed)",
            line={"color": "#333333"},
        )
    )
    if targets:
        figure.add_trace(
            go.Scatter(
                x=list(range(1, len(targets) + 1)),
                y=targets,
                mode="lines+markers",
                name="Actual",
                line={"color": "#2ca02c", "dash": "dash"},
            )
        )
    for model, values in predictions.items():
        figure.add_trace(
            go.Scatter(
                x=list(range(1, len(values) + 1)),
                y=values,
                mode="markers",
                name=model,
            )
        )
    figure.add_vline(x=0, line_width=1, line_color="#999999")
    figure.update_layout(
        xaxis={"title": "Laps from cutoff"},
        yaxis={"title": "Lap time (s)"},
        legend={"orientation": "h", "y": 1.08},
        margin={"t": 30},
    )
    return figure

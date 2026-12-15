"""Prediction browser: every model's forecast on any scored window."""

import streamlit as st

from tyrecliff.frontend.charts import prediction_chart
from tyrecliff.frontend.data import load_dataset, prediction_frame, race_labels

DEFAULT_MODELS = ["last_value", "torch_gru", "torch_lstm", "linear_trend"]


def render() -> None:
    st.title("Prediction browser")
    st.caption(
        "Precomputed forecasts from the eight-model comparison — the same paired "
        "predictions behind the report tables, browsable window by window."
    )
    dataset = load_dataset()
    frame = prediction_frame()
    labels = race_labels()
    scored = frame[["race_id", "driver", "cutoff_lap"]].drop_duplicates()
    race_id = st.selectbox("Race", sorted(scored["race_id"].unique()), format_func=labels.get)
    race_rows = scored[scored["race_id"] == race_id]
    driver = st.selectbox("Driver", sorted(race_rows["driver"].unique(), key=int))
    driver_rows = race_rows[race_rows["driver"] == driver]
    cutoff = st.selectbox("Cutoff lap", sorted(driver_rows["cutoff_lap"].unique()))

    window = next(
        w
        for w in dataset["windows"]
        if (w["race_id"], w["driver"], w["cutoff_lap"]) == (race_id, driver, cutoff)
    )
    rows = frame[
        (frame["race_id"] == race_id)
        & (frame["driver"] == driver)
        & (frame["cutoff_lap"] == cutoff)
    ].copy()
    rows["error"] = rows["predicted_seconds"] - rows["actual_seconds"]

    st.markdown(
        f"**{labels.get(race_id, race_id)}** · driver {driver} · cutoff {cutoff} · "
        f"{window['compound']} · tyre age {window['tyre_age']} · split {window['split']} · "
        f"cliff: {window['cliff_status']}"
    )

    table = rows[["model", "horizon", "predicted_seconds", "actual_seconds", "error"]]
    table = table.sort_values(["horizon", "model"])
    st.dataframe(table, hide_index=True, width="stretch")
    st.caption("Predicted seconds and signed error (prediction − actual) per horizon.")

    best = (
        rows.assign(abs_error=rows["error"].abs())
        .loc[lambda df: df.groupby("horizon")["abs_error"].idxmin()][["horizon", "model", "error"]]
        .rename(columns={"model": "closest model"})
    )
    st.dataframe(best, hide_index=True)

    models = sorted(rows["model"].unique())
    selected = st.multiselect("Models on chart", models, default=DEFAULT_MODELS)
    predictions = {
        model: list(group.sort_values("horizon")["predicted_seconds"])
        for model, group in rows[rows["model"].isin(selected)].groupby("model")
    }
    st.plotly_chart(
        prediction_chart(window["history_seconds"], window["target_seconds"], predictions),
        width="stretch",
    )

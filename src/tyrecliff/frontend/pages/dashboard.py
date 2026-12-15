"""Results dashboard: accuracy, curves, ablations, cliffs and gradients."""

import streamlit as st

from tyrecliff.frontend.charts import (
    ablation_chart,
    ablation_table,
    cliff_table,
    curve_chart,
    curve_frame,
    gradient_chart,
    model_accuracy_table,
    stint_bucket_table,
)
from tyrecliff.frontend.data import load_comparison, load_dataset


def render() -> None:
    st.title("Results dashboard")
    comparison = load_comparison()
    dataset = load_dataset()
    accuracy, curves_tab, cliffs_tab, gradients_tab = st.tabs(
        ["Accuracy", "Curves & ablations", "Cliff detection", "Gradients"]
    )

    with accuracy:
        split = st.radio("Split", ["validation", "test"], horizontal=True)
        st.subheader("Model accuracy")
        st.dataframe(model_accuracy_table(comparison, split), hide_index=True, width="stretch")
        st.caption("Weighted over compounds and horizons; identical window keys per model.")
        st.subheader("Short vs long stints")
        buckets = stint_bucket_table(comparison, dataset, split)
        median = int(buckets["median_stint"].iat[0]) if not buckets.empty else 0
        st.caption(f"Bucket boundary: median stint length {median} laps in the {split} split.")
        pivot = buckets.pivot(index="model", columns="bucket", values=["MAE (s)", "RMSE (s)"])
        st.dataframe(pivot, width="stretch")

    with curves_tab:
        frames = curve_frame(comparison["curves"] + comparison["ablation_curves"])
        models = sorted(frames["model"].unique())
        variants = sorted(frames["variant"].unique())
        selected = st.multiselect("Models", models, default=models)
        variant = st.selectbox("Variant", variants)
        st.plotly_chart(curve_chart(frames, selected, variant), width="stretch")
        st.subheader("Ablation summary (final-epoch validation RMSE)")
        table = ablation_table(comparison["curves"], comparison["ablation_curves"])
        st.dataframe(table, hide_index=True, width="stretch")
        st.plotly_chart(ablation_chart(table), width="stretch")
        st.caption(
            "Single seed, fixed 20 epochs, no early stopping; differences below "
            "~0.05 s are within curve noise."
        )

    with cliffs_tab:
        split = st.radio("Split", ["validation", "test"], horizontal=True, key="cliff_split")
        table = cliff_table(comparison, split)
        st.dataframe(table, hide_index=True, width="stretch")
        st.caption(
            "Observed = confirmed cliff windows; censored windows are excluded from "
            "classification. Onset MAE is measured in laps among matched windows."
        )

    with gradients_tab:
        gradients = comparison.get("input_gradients", [])
        if not gradients:
            st.info("No gradient data in the comparison artifact.")
            return
        st.plotly_chart(gradient_chart(gradients), width="stretch")
        st.caption(
            "Mean absolute gradient of the one-lap forecast with respect to each "
            "input lap on the longest validation stints. Recency dominates every model."
        )

"""Race and window explorer: lap charts, stints and prepared windows."""

import streamlit as st

from tyrecliff.frontend.charts import lap_chart, race_lap_frame
from tyrecliff.frontend.data import (
    load_dataset,
    race_labels,
    race_snapshot,
    race_windows,
)


def render() -> None:
    st.title("Race explorer")
    dataset = load_dataset()
    labels = race_labels()
    race_id = st.selectbox("Race", list(labels), format_func=labels.get)
    snapshot = race_snapshot(race_id)
    frame = race_lap_frame(snapshot)
    drivers = sorted(frame["driver"].unique(), key=int)
    driver = st.selectbox("Driver", drivers)

    windows = [window for window in race_windows(dataset, race_id) if window["driver"] == driver]
    cliff_laps = [
        window["cutoff_lap"] for window in windows if window["cliff_status"] == "observed"
    ]
    st.plotly_chart(lap_chart(frame, driver, cliff_laps), width="stretch")

    race_windows_all = race_windows(dataset, race_id)
    columns = st.columns(4)
    columns[0].metric("Lap rows", len(frame[frame["driver"] == driver]))
    columns[1].metric("Excluded (driver)", int(frame[frame["driver"] == driver]["excluded"].sum()))
    columns[2].metric("Windows (driver)", len(windows))
    columns[3].metric(
        "Observed cliffs (race)",
        sum(1 for window in race_windows_all if window["cliff_status"] == "observed"),
    )

    with st.expander("Stints"):
        stints = {}
        driver_laps = frame[frame["driver"] == driver]
        for stint, group in driver_laps.groupby("stint"):
            stints[stint] = {
                "laps": f"{group['lap'].min()}–{group['lap'].max()}",
                "compound": group["compound"].mode().iat[0] if not group["compound"].empty else "",
                "laps count": len(group),
            }
        st.dataframe(
            [{"stint": stint, **values} for stint, values in sorted(stints.items())],
            hide_index=True,
        )

    st.subheader("Window inspector")
    if not windows:
        st.info("No prepared windows for this driver.")
        return
    labels_by_cutoff = {
        window["cutoff_lap"]: (
            f"Lap {window['cutoff_lap']} · {window['compound']} · tyre age {window['tyre_age']}"
        )
        for window in windows
    }
    cutoff = st.selectbox("Cutoff lap", list(labels_by_cutoff), format_func=labels_by_cutoff.get)
    window = next(w for w in windows if w["cutoff_lap"] == cutoff)
    history = [
        {
            "lap": lap,
            "seconds": round(seconds, 3),
            "residual": round(residual, 3),
            "track temp (°C)": temperature,
        }
        for lap, seconds, residual, temperature in zip(
            window["history_laps"],
            window["history_seconds"],
            window["history_residuals"],
            window.get("history_track_temp_c", [None] * len(window["history_laps"])),
            strict=True,
        )
    ]
    st.dataframe(history, hide_index=True)
    targets = window["target_seconds"]
    target_text = ", ".join(f"{value:.3f}" for value in targets) or "none (censored)"
    onset = window["cliff_onset"]
    cliff_text = window["cliff_status"] + (f" (onset +{onset})" if onset else "")
    st.markdown(
        f"**Targets (s):** {target_text} · **Cliff:** {cliff_text}"
        f" · **Pace offset:** {window['pace_offset']:.2f} s"
    )

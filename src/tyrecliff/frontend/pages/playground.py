"""Strategy playground: live one-stop replay with adjustable assumptions."""

import streamlit as st

from tyrecliff.frontend.charts import loss_sweep_chart, stop_curve_chart
from tyrecliff.frontend.data import (
    load_cases,
    load_dataset,
    race_distance,
    race_labels,
    race_windows,
    recorded_stop,
)
from tyrecliff.models.baselines import last_value, linear_trend
from tyrecliff.strategy.simulator import FreshTyre, simulate

FORECASTERS = {
    "linear (frozen, ADR 0005)": linear_trend,
    "last value": last_value,
}
SWEEP_LOSSES = [5.0 + 0.5 * step for step in range(71)]


def _simulate(
    dataset: dict,
    race_id: str,
    cutoff: int,
    history: list[float],
    fresh_first: float,
    degradation: float,
    losses: list[float],
    forecaster: str,
) -> dict[float, object]:
    forecast_fn = FORECASTERS[forecaster]
    horizon = dataset["settings"]["horizon"]
    forecasts = tuple(forecast_fn(history, lead) for lead in range(1, horizon + 1))
    fresh = FreshTyre(first_lap_seconds=fresh_first, degradation_seconds_per_lap=degradation)
    distance = race_distance(dataset, race_id)
    return {
        loss: simulate(
            cutoff_lap=cutoff,
            race_laps=distance,
            current_forecast=forecasts,
            fresh_tyre=fresh,
            pit_loss_seconds=loss,
        )
        for loss in losses
    }


def _select_case(
    dataset: dict,
) -> tuple[dict, str, str, int, int | None, float, float, list, int | None]:
    """Returns (window, race_id, driver, cutoff, recorded stop, defaults...)."""
    source = st.radio("Case source", list(FROZEN_AND_CUSTOM), horizontal=True, key="pg_source")
    if source == "Frozen cases":
        cases = load_cases()["cases"]
        names = [case["name"] for case in cases]
        name = st.selectbox("Case", names, key="pg_case")
        case = cases[names.index(name)]
        race_id, driver, cutoff = case["race_id"], case["driver"], case["cutoff_lap"]
        matches = [
            window
            for window in dataset["windows"]
            if (window["race_id"], window["driver"], window["cutoff_lap"])
            == (race_id, driver, cutoff)
        ]
        if not matches:
            raise FileNotFoundError(f"Prepared window missing for frozen case {name}")
        window = matches[0]
        return (
            window,
            race_id,
            driver,
            cutoff,
            case["actual_stop_lap"],
            case["fresh_tyre"]["first_lap_seconds"],
            case["fresh_tyre"]["degradation_seconds_per_lap"],
            case["pit_loss_seconds"],
        )
    labels = race_labels()
    race_id = st.selectbox("Race", list(labels), format_func=labels.get, key="pg_race")
    windows = [w for w in race_windows(dataset, race_id) if w["split"] != "train"]
    drivers = sorted({w["driver"] for w in windows}, key=int)
    driver = st.selectbox("Driver", drivers, key="pg_driver")
    driver_windows = [w for w in windows if w["driver"] == driver]
    cutoff = st.selectbox("Cutoff lap", [w["cutoff_lap"] for w in driver_windows], key="pg_cutoff")
    window = next(w for w in driver_windows if w["cutoff_lap"] == cutoff)
    return (
        window,
        race_id,
        driver,
        cutoff,
        recorded_stop(dataset, race_id, driver, cutoff),
        window["history_seconds"][-1],
        0.03,
        [20.0, 23.0, 26.0],
    )


FROZEN_AND_CUSTOM = ["Frozen cases", "Custom window"]


def render() -> None:
    st.title("Strategy playground")
    st.caption(
        "One-stop counterfactual replay from a single fixed-cutoff forecast. "
        "Assumptions are yours to change — the frozen cases keep ADR 0005's defaults."
    )
    dataset = load_dataset()
    try:
        (
            window,
            race_id,
            driver,
            cutoff,
            actual_stop,
            default_fresh,
            default_deg,
            default_losses,
        ) = _select_case(dataset)
    except (FileNotFoundError, StopIteration) as error:
        st.error(str(error))
        return
    history = window["history_seconds"]
    distance = race_distance(dataset, race_id)

    state_key = f"{race_id}:{driver}:{cutoff}"
    if st.session_state.get("pg_state") != state_key:
        st.session_state["pg_state"] = state_key
        st.session_state["pg_fresh"] = default_fresh
        st.session_state["pg_deg"] = default_deg
        st.session_state["pg_loss"] = sorted(default_losses)[len(default_losses) // 2]
        st.session_state["pg_forecaster"] = next(iter(FORECASTERS))
    low = min(history[-1] - 3.0, default_fresh - 0.5)
    high = max(history[-1] + 3.0, default_fresh + 0.5)
    fresh = st.slider(
        "Fresh first lap (s)",
        min_value=round(low, 2),
        max_value=round(high, 2),
        step=0.05,
        key="pg_fresh",
    )
    degradation = st.slider(
        "Fresh degradation (s/lap)",
        min_value=0.0,
        max_value=0.15,
        step=0.005,
        format="%.3f",
        key="pg_deg",
    )
    loss = st.slider("Pit loss (s)", min_value=5.0, max_value=40.0, step=0.5, key="pg_loss")
    forecaster = st.radio(
        "Current-tyre forecaster", list(FORECASTERS), horizontal=True, key="pg_forecaster"
    )

    replays = _simulate(dataset, race_id, cutoff, history, fresh, degradation, [loss], forecaster)
    replay = replays[loss]
    stay = replay.stay_out.remaining_seconds
    best = min(replay.stops, key=lambda plan: plan.remaining_seconds)
    selected = replay.recommended
    try:
        recorded = replay.plan_for(actual_stop) if actual_stop is not None else None
    except ValueError:
        recorded = None

    columns = st.columns(4)
    columns[0].metric("Stay out (s)", f"{stay:.1f}")
    columns[1].metric(
        "Best stop",
        f"lap {best.stop_lap} · {best.remaining_seconds:.1f} s" if replay.stops else "—",
    )
    if recorded is not None:
        columns[2].metric(f"Recorded (lap {actual_stop})", f"{recorded.remaining_seconds:.1f} s")
        columns[3].metric(
            "Selected gain vs recorded",
            f"{recorded.remaining_seconds - selected.remaining_seconds:+.1f} s",
        )
    else:
        columns[2].metric("Recorded stop", "none / out of range")
        columns[3].metric(
            "Selected", f"lap {selected.stop_lap}" if selected.stop_lap else "stay out"
        )

    st.plotly_chart(
        stop_curve_chart(
            [(plan.stop_lap, plan.remaining_seconds) for plan in replay.stops],
            stay,
            actual_stop,
            (best.stop_lap, best.remaining_seconds) if replay.stops else None,
        ),
        width="stretch",
    )

    sweep = _simulate(
        dataset, race_id, cutoff, history, fresh, degradation, SWEEP_LOSSES, forecaster
    )
    bests = [
        min((plan.remaining_seconds for plan in sweep[value].stops), default=None)
        for value in SWEEP_LOSSES
    ]
    crossover = next(
        (
            value
            for value, total in zip(SWEEP_LOSSES, bests, strict=True)
            if total is not None and total >= stay
        ),
        None,
    )
    st.plotly_chart(loss_sweep_chart(SWEEP_LOSSES, stay, bests, crossover), width="stretch")
    if crossover is None:
        st.success("Pitting wins across the whole 5–40 s loss range under these assumptions.")
    elif crossover <= SWEEP_LOSSES[0]:
        st.warning("Staying out wins across the whole 5–40 s loss range under these assumptions.")
    else:
        st.info(f"The decision flips at ≈ {crossover:.1f} s pit loss.")

    break_even = _break_even(
        dataset, race_id, cutoff, history, fresh, degradation, loss, forecaster
    )
    if break_even is None:
        st.caption(
            f"No stop beats staying out at {loss:.1f} s loss even with the fresh first lap "
            "5 s quicker than the last observed lap."
        )
    else:
        st.caption(
            f"Break-even at {loss:.1f} s loss: any stop wins once the fresh first lap is "
            f"≤ {break_even:.2f} s (current anchor {fresh:.2f} s)."
        )
    st.caption(
        f"{race_labels().get(race_id, race_id)} · driver {driver} · cutoff {cutoff}/{distance}"
        f" · tyre age {window['tyre_age']} · {window['compound']}"
        + (f" · recorded stop lap {actual_stop}" if actual_stop else "")
    )


def _break_even(
    dataset: dict,
    race_id: str,
    cutoff: int,
    history: list[float],
    fresh: float,
    degradation: float,
    loss: float,
    forecaster: str,
) -> float | None:
    """Slowest fresh first lap, scanned downward, at which any stop wins."""
    pace = fresh
    floor = history[-1] - 5.0
    while pace - 0.1 > floor:
        pace -= 0.1
        replays = _simulate(
            dataset, race_id, cutoff, history, pace, degradation, [loss], forecaster
        )
        if replays[loss].recommended.stop_lap is not None:
            return pace
    return None

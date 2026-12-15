"""Build a replay using only the selected prepared window's observed history."""

import json
import logging
from math import isfinite
from pathlib import Path

from tyrecliff.models.baselines import linear_trend
from tyrecliff.models.wear import curve_slope
from tyrecliff.strategy.simulator import FreshTyre, Replay, simulate
from tyrecliff.strategy.traffic import (
    gap_map,
    rival_pits_by_race,
    traffic_series,
)

logger = logging.getLogger(__name__)


def replay_case(
    dataset: dict,
    case: dict,
    forecaster=linear_trend,
    wear_path: Path | None = None,
    races_dir: Path | None = None,
) -> dict[float, Replay]:
    if dataset["schema_version"] != 1:
        raise ValueError("Unsupported prepared schema")
    cutoff = case["cutoff_lap"]
    windows = [
        w
        for w in dataset["windows"]
        if (w["race_id"], w["driver"], w["cutoff_lap"]) == (case["race_id"], case["driver"], cutoff)
    ]
    if len(windows) != 1:
        raise ValueError("Scenario must identify one prepared race, driver and cutoff window")
    (window,) = windows
    history = window["history_seconds"]
    if (
        len(history) < 2
        or window["history_laps"] != list(range(cutoff - len(history) + 1, cutoff + 1))
        or any(not isfinite(seconds) or seconds <= 0 for seconds in history)
    ):
        raise ValueError(
            "Scenario needs finite lap times from contiguous history through the cutoff"
        )
    horizon = dataset["settings"]["horizon"]
    forecasts = tuple(forecaster(history, lead) for lead in range(1, horizon + 1))
    fresh = FreshTyre(**case["fresh_tyre"])
    losses = case["pit_loss_seconds"]
    if not losses or len(set(losses)) != len(losses):
        raise ValueError("Supply distinct pit losses for sensitivity analysis")
    wear = (
        json.loads(Path(wear_path).read_text(encoding="utf-8")) if wear_path is not None else None
    )
    current_degradation = case.get("current_degradation_seconds_per_lap")
    if current_degradation is None and wear is not None:
        # Old-tyre pace degrades at the wear-curve slope at the decision age
        # instead of being carried flat.
        knots = tuple(wear["weights"]["knot_ages"])
        vector = wear["weights"]["wear"].get(window["compound"])
        current_degradation = (
            max(0.0, curve_slope(vector, window["tyre_age"], knots)) if vector is not None else 0.0
        )
    traffic = None
    if races_dir is not None and wear is not None:
        gaps = gap_map(Path(races_dir), case["race_id"])
        pits = rival_pits_by_race(dataset["laps"]).get(case["race_id"], {})
        traffic = traffic_series(
            gaps,
            pits,
            case["driver"],
            cutoff + 1,
            case["scheduled_laps"],
            wear["weights"]["traffic"],
        )

    runs = {
        loss: simulate(
            cutoff_lap=cutoff,
            race_laps=case["scheduled_laps"],
            current_forecast=forecasts,
            fresh_tyre=fresh,
            pit_loss_seconds=loss,
            current_degradation_seconds_per_lap=current_degradation or 0.0,
            traffic_seconds=traffic,
            rejoin_penalty_seconds=case.get("rejoin_penalty_seconds", 0.0),
            rejoin_window=case.get("rejoin_window", 0),
        )
        for loss in sorted(losses)
    }
    logger.info(
        "strategy_replayed race_id=%s driver=%s cutoff=%s candidates=%s losses=%s",
        case["race_id"],
        case["driver"],
        cutoff,
        len(next(iter(runs.values())).stops),
        len(runs),
    )
    return runs

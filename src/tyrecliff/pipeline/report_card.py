"""Grade every recorded pit stop at a pre-decision cutoff under measured assumptions.

For each stopover in the collection the pit wall is asked: standing at a cutoff a few laps
before the recorded stop, with only the observed history, does the recorded call beat staying
out and the best one-stop alternative? The grade records the stay-out and best-stop totals, the
recorded plan's total, the time lost versus the best window, a decisiveness band from the
stay-out margin, and whether the recorded call was optimal at three pit losses. Assumptions are
the measured ones: fresh-tyre gain per season from the difference-in-differences audit, per-
compound fresh degradation as the wear-curve slope from the fitted wear model, the frozen
pit-loss grid, and the pre-registered linear forecaster. Old-tyre pace is carried flat
(measured worn slope ≈ 0).
"""

import json
import logging
from collections import defaultdict
from pathlib import Path

from tyrecliff.core.artifacts import atomic_write, json_text
from tyrecliff.models.baselines import linear_trend
from tyrecliff.models.wear import curve_slope, curve_value
from tyrecliff.strategy.simulator import FreshTyre, simulate
from tyrecliff.strategy.traffic import gap_map, rival_pits_by_race, traffic_series

logger = logging.getLogger(__name__)
HORIZON = 3
DECISION_OFFSETS = (3, 4, 5)
PIT_LOSSES = (20.0, 23.0, 26.0)
PRIMARY_LOSS = 23.0
# Median fresh-tyre gain per season, difference-in-differences audit of 2026-12-15.
FRESH_GAIN = {"2023": 1.29, "2024": 1.42, "2025": 1.30}
WEAR_CURVE_AGES = (5, 30)
# Stops within this many seconds of the best stop form the reported window.
BEST_WINDOW_S = 0.5


def wear_degradations(wear: dict) -> dict:
    """Per-compound fresh degradation: wear-curve slope from age 5 to 30.

    The slope comes from the two-way fixed-effects wear fit (fuel-controlled and
    monotone), not from raw within-stint deltas, which are dominated by warm-up
    and traffic noise.
    """
    young, old = WEAR_CURVE_AGES
    knots = tuple(wear["weights"]["knot_ages"])
    out = {}
    for compound, vector in wear["weights"]["wear"].items():
        change = curve_value(vector, old, knots) - curve_value(vector, young, knots)
        out[compound] = round(change / (old - young), 4)
    return out


def _replay(context, race, decision, history, fresh, loss, current_degradation, traffic):
    forecasts = tuple(linear_trend(history, lead) for lead in range(1, HORIZON + 1))
    return simulate(
        cutoff_lap=decision,
        race_laps=context["scheduled"][race],
        current_forecast=forecasts,
        fresh_tyre=fresh,
        pit_loss_seconds=loss,
        current_degradation_seconds_per_lap=current_degradation,
        traffic_seconds=traffic,
    )


def grade(
    dataset_path: Path,
    output_path: Path,
    wear_path: Path = Path("artifacts/wear.json"),
    races_dir: Path = Path("data/raw"),
) -> dict:
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    if dataset["schema_version"] != 1:
        raise ValueError("Unsupported prepared schema")
    wear = json.loads(wear_path.read_text(encoding="utf-8"))
    laps = dataset["laps"]
    windows = {
        (window["race_id"], window["driver"], window["cutoff_lap"]): window
        for window in dataset["windows"]
    }
    eligible: dict = defaultdict(list)
    scheduled: dict = {}
    pit_ins: dict = defaultdict(list)
    for lap in laps:
        scheduled[lap["race_id"]] = max(scheduled.get(lap["race_id"], 0), lap["number"])
        key = (lap["race_id"], lap["driver"])
        if "pit_in" in lap["exclusions"]:
            pit_ins[key].append((lap["number"], lap["stint"], lap["compound"]))
            continue
        if lap["exclusions"]:
            continue
        eligible[key].append(lap)
    for driver_laps in eligible.values():
        driver_laps.sort(key=lambda entry: entry["number"])
    degradations = wear_degradations(wear)
    knots = tuple(wear["weights"]["knot_ages"])
    traffic_coeff = wear["weights"]["traffic"]
    pits_by_race = rival_pits_by_race(laps)
    gap_cache: dict = {}
    traffic_cache: dict = {}

    def traffic_for(race, driver):
        if race not in gap_cache:
            gap_cache[race] = gap_map(races_dir, race)
        key = (race, driver)
        if key not in traffic_cache:
            traffic_cache[key] = traffic_series(
                gap_cache[race],
                pits_by_race.get(race, {}),
                driver,
                1,
                scheduled[race],
                traffic_coeff,
            )
        return traffic_cache[key]

    context = {"scheduled": scheduled}
    grades = []
    ungraded = 0
    for (race, driver), stopovers in sorted(pit_ins.items()):
        season = race.split("/")[0]
        gain = FRESH_GAIN.get(season)
        if gain is None or not eligible.get((race, driver)):
            ungraded += len(stopovers)
            continue
        for stop_lap, stint, compound in stopovers:
            decision = next(
                (
                    candidate
                    for candidate in (stop_lap - offset for offset in DECISION_OFFSETS)
                    if (race, driver, candidate) in windows
                ),
                None,
            )
            window = windows.get((race, driver, decision)) if decision else None
            if decision is None or window is None or not 0 < decision < stop_lap < scheduled[race]:
                ungraded += 1
                continue
            history = window["history_seconds"]
            degradation = degradations.get(compound)
            if degradation is None or degradation <= 0:
                # No usable wear curve (scarce compound, unphysical slope): ungradeable.
                ungraded += 1
                continue
            vector = wear["weights"]["wear"].get(compound)
            current_degradation = max(0.0, curve_slope(vector, window["tyre_age"], knots))
            traffic = traffic_for(race, driver)[decision:]
            fresh = FreshTyre(
                first_lap_seconds=history[-1] - gain,
                degradation_seconds_per_lap=degradation,
            )
            optimal_at_losses = {}
            primary = None
            for loss in PIT_LOSSES:
                replay = _replay(
                    context,
                    race,
                    decision,
                    history,
                    fresh,
                    loss,
                    current_degradation,
                    traffic,
                )
                best = replay.recommended
                optimal_at_losses[str(int(loss))] = best.stop_lap == stop_lap
                if loss == PRIMARY_LOSS:
                    primary = replay
            if primary is None:
                ungraded += 1
                continue
            best = primary.recommended
            stay_out = primary.stay_out
            recorded = primary.plan_for(stop_lap)
            margin = best.remaining_seconds - stay_out.remaining_seconds
            best_stop = min(primary.stops, key=lambda plan: plan.remaining_seconds)
            near = [
                plan.stop_lap
                for plan in primary.stops
                if plan.remaining_seconds - best_stop.remaining_seconds < BEST_WINDOW_S
            ]
            breakeven = stay_out.remaining_seconds - (best_stop.remaining_seconds - PRIMARY_LOSS)
            grades.append(
                {
                    "race_id": race,
                    "driver": driver,
                    "stop_lap": stop_lap,
                    "stint": stint,
                    "compound": compound,
                    "decision_lap": decision,
                    "laps_remaining": scheduled[race] - decision,
                    "stay_out_s": round(stay_out.remaining_seconds, 2),
                    "best_stop_lap": best.stop_lap,
                    "best_s": round(best.remaining_seconds, 2),
                    "recorded_s": round(recorded.remaining_seconds, 2),
                    "time_lost_s": round(recorded.remaining_seconds - best.remaining_seconds, 2),
                    "margin_s": round(margin, 2),
                    "best_window": [min(near), max(near)] if near else None,
                    "breakeven_pit_loss_s": round(breakeven, 2),
                    "decisiveness": (
                        "toss-up"
                        if abs(margin) < 0.5
                        else "close"
                        if abs(margin) < 2.0
                        else "clear"
                    ),
                    "recorded_optimal": best.stop_lap == stop_lap,
                    "optimal_at_losses": optimal_at_losses,
                }
            )
    graded = len(grades)
    optimal = sum(1 for entry in grades if entry["recorded_optimal"])
    result = {
        "schema_version": 1,
        "dataset_id": dataset["dataset_id"],
        "split_id": dataset["split_id"],
        "settings": {
            "forecaster": "linear_trend",
            "horizon": HORIZON,
            "decision_offsets": list(DECISION_OFFSETS),
            "pit_losses": list(PIT_LOSSES),
            "primary_loss": PRIMARY_LOSS,
            "fresh_gain_by_season": FRESH_GAIN,
            "fresh_degradation_by_compound": degradations,
            "degradation_source": (
                f"fresh: wear-curve slope {WEAR_CURVE_AGES[0]}→{WEAR_CURVE_AGES[1]}; old: "
                f"curve slope at decision tyre age; from {wear_path.name}"
            ),
            "traffic": "recorded gap penalties with clean-air window after rival pits",
            "note": "measured assumptions incl. traffic; rejoin penalty off",
        },
        "summary": {
            "graded": graded,
            "ungraded": ungraded,
            "optimal": optimal,
            "optimal_share": round(optimal / graded, 4) if graded else None,
            "optimal_share_by_loss": {
                str(int(loss)): (
                    round(
                        sum(1 for entry in grades if entry["optimal_at_losses"][str(int(loss))])
                        / graded,
                        4,
                    )
                    if graded
                    else None
                )
                for loss in PIT_LOSSES
            },
        },
        "grades": grades,
    }
    atomic_write(output_path, lambda path: path.write_text(json_text(result), encoding="utf-8"))
    logger.info(
        "report_card graded=%s ungraded=%s optimal_share=%s",
        graded,
        ungraded,
        result["summary"]["optimal_share"],
    )
    return result

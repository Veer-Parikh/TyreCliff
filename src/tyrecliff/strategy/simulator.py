"""Single-driver, one-stop counterfactuals from one fixed lap-end forecast."""

from dataclasses import dataclass
from itertools import accumulate
from math import isfinite
from typing import Sequence


@dataclass(frozen=True)
class FreshTyre:
    first_lap_seconds: float
    degradation_seconds_per_lap: float


@dataclass(frozen=True)
class Plan:
    stop_lap: int | None
    current_tyre_seconds: float
    fresh_tyre_seconds: float
    pit_loss_seconds: float

    @property
    def remaining_seconds(self) -> float:
        return self.current_tyre_seconds + self.fresh_tyre_seconds + self.pit_loss_seconds


@dataclass(frozen=True)
class Replay:
    stay_out: Plan
    stops: tuple[Plan, ...]

    @property
    def recommended(self) -> Plan:
        # A tie favors staying out, then the earliest stop among equivalent stops.
        return min((self.stay_out, *self.stops), key=lambda plan: plan.remaining_seconds)

    def plan_for(self, stop_lap: int | None) -> Plan:
        if stop_lap is None:
            return self.stay_out
        for plan in self.stops:
            if plan.stop_lap == stop_lap:
                return plan
        raise ValueError(f"Reference stop lap {stop_lap} is outside the simulated range")


def simulate(
    *,
    cutoff_lap: int,
    race_laps: int,
    current_forecast: Sequence[float],
    fresh_tyre: FreshTyre,
    pit_loss_seconds: float,
    current_degradation_seconds_per_lap: float = 0.0,
    traffic_seconds: Sequence[float] | None = None,
    rejoin_penalty_seconds: float = 0.0,
    rejoin_window: int = 0,
) -> Replay:
    """Keep the current tyres through pit-in and reset pace on the next lap.

    ``traffic_seconds`` adds a per-lap dirty-air penalty to every remaining lap
    of both branches; ``rejoin_penalty_seconds`` over ``rejoin_window`` laps
    charges the stop branches for rejoining in traffic after the stop.
    """
    if not (type(cutoff_lap) is int and type(race_laps) is int and 0 < cutoff_lap < race_laps):
        raise ValueError("Cutoff and scheduled distance must be integer laps with laps remaining")
    if len(current_forecast) == 0 or any(
        not isfinite(seconds) or seconds <= 0 for seconds in current_forecast
    ):
        raise ValueError("Current-tyre forecast must contain positive, finite lap times")
    if not isfinite(fresh_tyre.first_lap_seconds) or fresh_tyre.first_lap_seconds <= 0:
        raise ValueError("Fresh-tyre first-lap pace must be positive and finite")
    degradation = fresh_tyre.degradation_seconds_per_lap
    if not isfinite(degradation) or degradation < 0:
        raise ValueError("Fresh-tyre degradation must be finite and nonnegative")
    if not isfinite(pit_loss_seconds) or pit_loss_seconds < 0:
        raise ValueError("Pit loss must be finite and nonnegative")
    if (
        not isfinite(current_degradation_seconds_per_lap)
        or current_degradation_seconds_per_lap < 0
    ):
        raise ValueError("Current-tyre degradation must be finite and nonnegative")
    traffic: tuple[float, ...] | None = None
    if traffic_seconds is not None:
        traffic = tuple(traffic_seconds)
        if len(traffic) != race_laps - cutoff_lap or any(
            not isfinite(value) or value < 0 for value in traffic
        ):
            raise ValueError(
                "Traffic penalties must cover the remaining laps, finite and nonnegative"
            )
    if not isfinite(rejoin_penalty_seconds) or rejoin_penalty_seconds < 0:
        raise ValueError("Rejoin penalty must be finite and nonnegative")
    if type(rejoin_window) is not int or rejoin_window < 0:
        raise ValueError("Rejoin window must be a nonnegative integer")

    remaining = race_laps - cutoff_lap
    # Carry the last forecast forward past the horizon, degrading at the
    # old-tyre rate; zero keeps the measured-flat default.
    current = tuple(current_forecast[:remaining])
    tail = remaining - len(current)
    current += tuple(
        current[-1] + current_degradation_seconds_per_lap * step
        for step in range(1, tail + 1)
    )
    current_totals = tuple(
        accumulate(
            (
                seconds + (traffic[index] if traffic else 0.0)
                for index, seconds in enumerate(current)
            ),
            initial=0.0,
        )
    )
    fresh_laps = tuple(
        fresh_tyre.first_lap_seconds + age * degradation for age in range(remaining - 1)
    )
    fresh_totals = tuple(accumulate(fresh_laps, initial=0.0))
    traffic_after = tuple(
        (sum(traffic[before:]) if traffic else 0.0) for before in range(remaining)
    )
    return Replay(
        stay_out=Plan(None, current_totals[-1], 0.0, 0.0),
        stops=tuple(
            Plan(
                cutoff_lap + before_stop,
                current_totals[before_stop],
                fresh_totals[remaining - before_stop]
                + traffic_after[before_stop]
                + rejoin_penalty_seconds * min(rejoin_window, remaining - before_stop),
                pit_loss_seconds,
            )
            for before_stop in range(1, remaining)
        ),
    )

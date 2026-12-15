from collections import defaultdict
from statistics import median

from tyrecliff.prep.laps import Lap

HISTORY = 5
HORIZON = 3
CLIFF_SECONDS = 1.0


def cliff_onset(
    history_seconds: list[float], future_seconds: list[float], delta: float
) -> int | None:
    threshold = median(history_seconds) + delta
    return next(
        (
            offset
            for offset, (left, right) in enumerate(zip(future_seconds, future_seconds[1:]), start=1)
            if left >= threshold and right >= threshold
        ),
        None,
    )


def _contiguous(previous: Lap, current: Lap) -> bool:
    return (
        current.number == previous.number + 1
        and current.stint == previous.stint
        and current.compound == previous.compound
    )


def _make_windows(segment: list[Lap]) -> list[dict]:
    windows = []
    for index in range(HISTORY - 1, len(segment)):
        lap = segment[index]
        history = segment[index + 1 - HISTORY : index + 1]
        future = segment[index + 1 : index + 1 + HORIZON]
        history_seconds = [item.seconds for item in history]
        target_seconds = [item.seconds for item in future]
        onset = cliff_onset(history_seconds, target_seconds, CLIFF_SECONDS)
        windows.append(
            {
                "driver": lap.driver,
                "stint": lap.stint,
                "compound": lap.compound,
                "tyre_age": lap.tyre_age,
                "cutoff_lap": lap.number,
                "history_laps": [item.number for item in history],
                "history_seconds": history_seconds,
                "target_seconds": target_seconds,
                "cliff_onset": onset,
                "cliff_status": (
                    "observed"
                    if onset is not None
                    else "negative"
                    if len(future) == HORIZON
                    else "censored"
                ),
            }
        )
    return windows


def build_windows(laps: list[Lap]) -> list[dict]:
    drivers: dict[str, list[Lap]] = defaultdict(list)
    for lap in laps:
        drivers[lap.driver].append(lap)
    windows = []
    for driver in sorted(drivers):
        segment: list[Lap] = []
        for lap in sorted(drivers[driver], key=lambda item: item.number):
            if segment and (lap.exclusions or not _contiguous(segment[-1], lap)):
                windows.extend(_make_windows(segment))
                segment = []
            if not lap.exclusions:
                segment.append(lap)
        windows.extend(_make_windows(segment))
    return windows

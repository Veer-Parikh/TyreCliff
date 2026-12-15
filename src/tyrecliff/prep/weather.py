"""Match observed track temperatures to lap end times."""

import csv
import io
import math
from bisect import bisect_right

from tyrecliff.prep.laps import elapsed_seconds


def temperatures_at_lap_ends(lap_rows: list[dict], weather_csv: str) -> list[float | None]:
    observations = {}
    for row in csv.DictReader(io.StringIO(weather_csv)):
        timestamp = elapsed_seconds(row.get("Time"))
        try:
            temperature = float(row.get("TrackTemp") or "")
        except ValueError:
            continue
        if timestamp is not None and math.isfinite(temperature):
            observations[timestamp] = temperature
    times = sorted(observations)
    values = []
    for lap in lap_rows:
        end = elapsed_seconds(lap.get("Time"))
        index = bisect_right(times, end) - 1 if end is not None else -1
        values.append(observations[times[index]] if index >= 0 else None)
    return values

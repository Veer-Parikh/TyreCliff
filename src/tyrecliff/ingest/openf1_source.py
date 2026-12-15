"""OpenF1 adapter producing FastF1-shaped lap tables without F1 authentication.

OpenF1 (https://openf1.org) publishes race sessions as REST endpoints. This
adapter assembles the same ``laps.csv`` columns the preparation stage consumes
(DriverNumber, LapNumber, Time, LapTime, Stint, Compound, TyreLife, PitInTime,
PitOutTime, TrackStatus) from stints, laps, weather and race-control
records, so the rest of the pipeline never sees the data source.

Per-lap track status is derived, not observed: race-control messages form a
status state machine and a lap is non-green when any caution was set during
its window or the state at its end is non-green. Safety-car deployments use
the ``SafetyCar`` category; flag tokens cover green, yellow, double yellow
and red. Blue, chequered and driver warnings never change track status.

Pit-stop marking comes from stint boundaries rather than the pit endpoint,
which OpenF1 does not serve for every season: the final lap of a stint is the
pit-in lap and the first lap of the next stint is the pit-out lap.
"""

import csv
import io
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from typing import Callable

from tyrecliff.pipeline.ingestion import Race

BASE_URL = "https://api.openf1.org/v1"
# OpenF1 documents 100 requests per minute but sheds load below that in
# practice; pace conservatively and rely on the 429 backoff.
MIN_REQUEST_INTERVAL = 1.0
# Stint ends may trail the last published lap by a lap or two (phantom stints
# at Spa 2024); only systematic gaps indicate a truncated response.
MAX_STINT_GAP = 3

GREEN = "1"
YELLOW = "2"
SAFETY_CAR = "4"
RED = "5"
VIRTUAL_SAFETY_CAR = "6"

_MESSAGE_COLUMNS = (
    "date",
    "category",
    "flag",
    "scope",
    "sector",
    "driver_number",
    "lap_number",
    "message",
)


def _iso(value: str) -> datetime:
    return datetime.fromisoformat(value)


def _elapsed(seconds: float) -> str:
    if seconds < 0:
        raise ValueError(f"Negative session duration: {seconds}")
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    return f"{int(hours)}:{int(minutes):02d}:{secs:06.3f}"


def _csv(rows: list[dict], columns: tuple[str, ...] | None = None) -> str:
    buffer = io.StringIO()
    fieldnames = columns or tuple(rows[0])
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def _status_events(messages: list[dict]) -> list[tuple[datetime, str]]:
    """Collapse race-control messages into a chronological status state machine."""
    events = []
    for message in sorted(messages, key=lambda item: _iso(item["date"])):
        code = None
        if message.get("category") == "SafetyCar":
            text = (message.get("message") or "").upper()
            if "ENDING" in text:
                code = GREEN
            elif "IN THIS LAP" in text:
                continue
            elif "VIRTUAL" in text:
                code = VIRTUAL_SAFETY_CAR
            else:
                code = SAFETY_CAR
        elif message.get("category") == "Flag" and message.get("scope") != "Driver":
            flag = (message.get("flag") or "").upper()
            if flag in {"GREEN", "CLEAR"}:
                code = GREEN
            elif flag in {"YELLOW", "DOUBLE YELLOW"}:
                code = YELLOW
            elif flag == "RED":
                code = RED
        if code is not None:
            events.append((_iso(message["date"]), code))
    return events


def _lap_status(start: datetime, end: datetime, events: list[tuple[datetime, str]]) -> str:
    """Non-green when a caution was set during the lap or the state at its end is non-green."""
    code = GREEN
    for when, value in events:
        if when > end:
            break
        if when > start and value != GREEN:
            return value
        code = value
    return code


def build_laps_csv(
    laps: list[dict],
    stints: list[dict],
    messages: list[dict],
    session_start: datetime,
) -> str:
    laps = sorted(laps, key=lambda row: (int(row["driver_number"]), int(row["lap_number"])))
    events = _status_events(messages)
    published = {(int(row["driver_number"]), int(row["lap_number"])) for row in laps}
    # A stint with no published laps is a data artifact: it contributes no
    # windows and must not create pit boundaries.
    stints = [
        row
        for row in stints
        if any(
            (int(row["driver_number"]), lap) in published
            for lap in range(int(row["lap_start"]), int(row["lap_end"]) + 1)
        )
    ]
    stint_map: dict[tuple[int, int], tuple] = {}
    for row in stints:
        driver = int(row["driver_number"])
        for lap in range(int(row["lap_start"]), int(row["lap_end"]) + 1):
            stint_map[(driver, lap)] = (
                row.get("stint_number"),
                row.get("compound") or "",
                row.get("tyre_age_at_start"),
                int(row["lap_start"]),
            )
    by_driver: dict[int, list[dict]] = {}
    for row in stints:
        by_driver.setdefault(int(row["driver_number"]), []).append(row)
    pit_in: set[tuple[int, int]] = set()
    pit_out: set[tuple[int, int]] = set()
    for driver, rows in by_driver.items():
        ordered = sorted(rows, key=lambda row: int(row["stint_number"]))
        for previous, following in zip(ordered, ordered[1:]):
            pit_in.add((driver, int(previous["lap_end"])))
            pit_out.add((driver, int(following["lap_start"])))
    rows = []
    for lap_row in laps:
        driver = int(lap_row["driver_number"])
        number = int(lap_row["lap_number"])
        raw_start = lap_row.get("date_start")
        if not isinstance(raw_start, str):
            # OpenF1 occasionally publishes records without a session timestamp.
            rows.append(
                {
                    "DriverNumber": str(driver),
                    "LapNumber": str(number),
                    "Time": "",
                    "LapTime": "",
                    "Stint": "",
                    "Compound": "",
                    "TyreLife": "",
                    "PitInTime": "",
                    "PitOutTime": "",
                    "TrackStatus": "0",
                    "IsAccurate": "",
                    "FastF1Generated": "",
                    "Deleted": "",
                }
            )
            continue
        start = _iso(raw_start)
        duration = lap_row.get("lap_duration")
        end = start + timedelta(seconds=duration) if duration is not None else start
        stint, compound, age, stint_start = stint_map.get((driver, number), (None, "", None, None))
        tyre_life = age + number - stint_start if age is not None and stint_start else ""
        pit_time = _elapsed((start - session_start).total_seconds())
        rows.append(
            {
                "DriverNumber": str(driver),
                "LapNumber": str(number),
                "Time": _elapsed((start - session_start).total_seconds()),
                "LapTime": _elapsed(duration) if duration is not None else "",
                "Stint": "" if stint is None else str(stint),
                "Compound": compound,
                "TyreLife": "" if tyre_life == "" else str(tyre_life),
                "PitInTime": pit_time if (driver, number) in pit_in else "",
                "PitOutTime": pit_time if (driver, number) in pit_out else "",
                "TrackStatus": _lap_status(start, end, events),
                "IsAccurate": "",
                "FastF1Generated": "",
                "Deleted": "",
            }
        )
    return _csv(rows)


def build_weather_csv(weather: list[dict], session_start: datetime) -> str:
    rows = []
    for sample in sorted(weather, key=lambda item: _iso(item["date"])):
        seconds = (_iso(sample["date"]) - session_start).total_seconds()
        temperature = sample.get("track_temperature")
        if seconds < 0 or temperature is None:
            continue
        rows.append({"Time": _elapsed(seconds), "TrackTemp": str(temperature)})
    return _csv(rows)


def build_messages_csv(messages: list[dict]) -> str:
    return _csv(messages, _MESSAGE_COLUMNS)


class OpenF1Source:
    """RaceSource over the OpenF1 REST API. Inject fetch for offline tests."""

    version = "openf1/1"

    def __init__(self, fetch: Callable[[str, dict], list] | None = None) -> None:
        self._fetch = fetch or self._http
        self._last_request = time.monotonic()

    def _http(self, url: str, params: dict) -> list:
        query = urllib.parse.urlencode(sorted(params.items()))
        for attempt in range(4):
            wait = MIN_REQUEST_INTERVAL - (time.monotonic() - self._last_request)
            if wait > 0:
                time.sleep(wait)
            self._last_request = time.monotonic()
            try:
                with urllib.request.urlopen(f"{url}?{query}", timeout=60) as response:
                    return json.load(response)
            except urllib.error.HTTPError as error:
                if error.code != 429 or attempt == 3:
                    raise
                # OpenF1 throttles bursts; back off before spending a retry.
                time.sleep(5 * (attempt + 1))
        raise AssertionError("unreachable")

    def _season(self, season: int) -> tuple[list[dict], list[dict]]:
        meetings = self._fetch(f"{BASE_URL}/meetings", {"year": season})
        sessions = self._fetch(f"{BASE_URL}/sessions", {"year": season, "session_name": "Race"})
        return meetings, sessions

    def schedule(self, season: int) -> list[Race]:
        meetings, sessions = self._season(season)
        raced = {row["meeting_key"] for row in sessions}
        eligible = sorted(
            (
                row
                for row in meetings
                if not row.get("is_cancelled") and row["meeting_key"] in raced
            ),
            key=lambda row: (row["date_start"], row["meeting_key"]),
        )
        return [
            Race(season, index, row["meeting_name"], row["date_start"][:10])
            for index, row in enumerate(eligible, start=1)
        ]

    def load(self, race: Race) -> dict[str, str]:
        meetings, sessions = self._season(race.season)
        matches = [
            row
            for row in meetings
            if row["meeting_name"] == race.event and row["date_start"][:10] == race.date
        ]
        if len(matches) != 1:
            raise ValueError(f"Meeting lookup failed for {race.season}/{race.event} on {race.date}")
        meeting_key = matches[0]["meeting_key"]
        race_sessions = [
            row
            for row in sessions
            if row["meeting_key"] == meeting_key and row["session_name"] == "Race"
        ]
        if len(race_sessions) != 1:
            raise ValueError(f"Race session lookup failed for {race.season}/{race.event}")
        session_key = race_sessions[0]["session_key"]
        laps = self._fetch(f"{BASE_URL}/laps", {"session_key": session_key})
        if not laps:
            raise ValueError(f"No lap data for {race.season}/{race.event}")
        stints = self._fetch(f"{BASE_URL}/stints", {"session_key": session_key})
        max_lap: dict[int, int] = {}
        for row in laps:
            driver = int(row["driver_number"])
            max_lap[driver] = max(max_lap.get(driver, 0), int(row["lap_number"]))
        for row in stints:
            driver = int(row["driver_number"])
            gap = int(row["lap_end"]) - max_lap.get(driver, 0)
            if gap > MAX_STINT_GAP:
                raise ValueError(
                    f"Incomplete lap data: driver {driver} stint ends {gap} laps "
                    "beyond the last lap"
                )
        params = {"session_key": session_key, "meeting_key": meeting_key}
        messages = self._optional(f"{BASE_URL}/race_control", params)
        session_start = _iso(race_sessions[0]["date_start"])
        tables = {
            "laps.csv": build_laps_csv(laps, stints, messages, session_start),
        }
        weather = self._optional(f"{BASE_URL}/weather", params)
        if weather:
            tables["weather_data.csv"] = build_weather_csv(weather, session_start)
        if messages:
            tables["race_control_messages.csv"] = build_messages_csv(messages)
        intervals = self._optional(f"{BASE_URL}/intervals", params)
        if intervals:
            tables["intervals.csv"] = _csv(intervals)
        return tables

    def fetch_intervals(self, race: Race) -> tuple[list[dict], datetime] | None:
        """Race interval rows plus the session start, or None when unavailable."""
        meetings, sessions = self._season(race.season)
        matches = [
            row
            for row in meetings
            if row["meeting_name"] == race.event and row["date_start"][:10] == race.date
        ]
        if len(matches) != 1:
            return None
        meeting_key = matches[0]["meeting_key"]
        race_sessions = [
            row
            for row in sessions
            if row["meeting_key"] == meeting_key and row["session_name"] == "Race"
        ]
        if len(race_sessions) != 1:
            return None
        session = race_sessions[0]
        rows = self._optional(f"{BASE_URL}/intervals", {"session_key": session["session_key"]})
        if not rows:
            return None
        return rows, _iso(session["date_start"])

    def _optional(self, url: str, params: dict) -> list:
        try:
            return self._fetch(url, params)
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return []
            raise

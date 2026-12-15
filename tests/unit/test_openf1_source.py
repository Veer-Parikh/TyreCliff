import csv
import io
import urllib.error
from datetime import datetime

import pytest

from tyrecliff.ingest.openf1_source import OpenF1Source, build_laps_csv
from tyrecliff.pipeline.ingestion import Race
from tyrecliff.prep.laps import elapsed_seconds, prepare_lap

SESSION_START = "2024-03-02T15:00:00+00:00"

MEETINGS = [
    {
        "meeting_key": 1,
        "meeting_name": "Pre-Season Testing",
        "date_start": "2024-02-20T10:00:00+00:00",
        "is_cancelled": False,
    },
    {
        "meeting_key": 2,
        "meeting_name": "Cancelled Grand Prix",
        "date_start": "2024-05-10T14:00:00+00:00",
        "is_cancelled": True,
    },
    {
        "meeting_key": 3,
        "meeting_name": "First Grand Prix",
        "date_start": SESSION_START,
        "is_cancelled": False,
    },
    {
        "meeting_key": 4,
        "meeting_name": "Second Grand Prix",
        "date_start": "2024-03-09T15:00:00+00:00",
        "is_cancelled": False,
    },
]
SESSIONS = [
    {
        "meeting_key": 2,
        "session_key": 20,
        "session_name": "Race",
        "date_start": "2024-05-10T14:00:00+00:00",
    },
    {"meeting_key": 3, "session_key": 30, "session_name": "Race", "date_start": SESSION_START},
    {
        "meeting_key": 4,
        "session_key": 40,
        "session_name": "Race",
        "date_start": "2024-03-09T15:00:00+00:00",
    },
]


def _lap(number: int, start: str, duration: float | None) -> dict:
    return {
        "driver_number": 1,
        "lap_number": number,
        "date_start": f"2024-03-02T{start}+00:00",
        "lap_duration": duration,
        "is_pit_out_lap": False,
    }


LAPS = [
    _lap(1, "15:01:00", 90.0),
    _lap(2, "15:02:30", 90.0),
    _lap(3, "15:04:00", 90.0),
    _lap(4, "15:05:30", 100.0),
    _lap(5, "15:07:10", 95.0),
]
LAPS[2]["is_pit_out_lap"] = True
STINTS = [
    {
        "driver_number": 1,
        "stint_number": 1,
        "lap_start": 1,
        "lap_end": 2,
        "compound": "SOFT",
        "tyre_age_at_start": 0,
    },
    {
        "driver_number": 1,
        "stint_number": 2,
        "lap_start": 3,
        "lap_end": 5,
        "compound": "HARD",
        "tyre_age_at_start": 2,
    },
]
MESSAGES = [
    {
        "date": "2024-03-02T15:00:30+00:00",
        "category": "Flag",
        "flag": "GREEN",
        "scope": "Track",
        "sector": None,
        "driver_number": None,
        "lap_number": None,
        "message": "GREEN LIGHT",
    },
    {
        "date": "2024-03-02T15:03:00+00:00",
        "category": "Flag",
        "flag": "DOUBLE YELLOW",
        "scope": "Sector",
        "sector": 2,
        "driver_number": None,
        "lap_number": None,
        "message": "DOUBLE YELLOW",
    },
    {
        "date": "2024-03-02T15:04:30+00:00",
        "category": "Flag",
        "flag": "CLEAR",
        "scope": "Sector",
        "sector": 2,
        "driver_number": None,
        "lap_number": None,
        "message": "CLEAR",
    },
    {
        "date": "2024-03-02T15:05:00+00:00",
        "category": "SafetyCar",
        "flag": None,
        "scope": None,
        "sector": None,
        "driver_number": None,
        "lap_number": None,
        "message": "SAFETY CAR DEPLOYED",
    },
    {
        "date": "2024-03-02T15:07:30+00:00",
        "category": "SafetyCar",
        "flag": None,
        "scope": None,
        "sector": None,
        "driver_number": None,
        "lap_number": None,
        "message": "SAFETY CAR ENDING",
    },
]
WEATHER = [
    {"date": "2024-03-02T14:59:00+00:00", "track_temperature": 25.0},
    {"date": "2024-03-02T15:01:00+00:00", "track_temperature": 40.0},
    {"date": "2024-03-02T15:06:00+00:00", "track_temperature": 41.5},
]
INTERVALS = [
    {
        "date": "2024-03-02T15:01:00+00:00",
        "driver_number": 1,
        "interval": 1.4,
        "gap_to_leader": 12.0,
    },
    {
        "date": "2024-03-02T15:02:30+00:00",
        "driver_number": 1,
        "interval": 0.8,
        "gap_to_leader": 11.0,
    },
]


class FakeApi:
    """Endpoint dispatcher standing in for the OpenF1 HTTP client."""

    def __init__(self) -> None:
        self.missing = frozenset()
        self.laps = LAPS
        self.stints = STINTS

    def __call__(self, url: str, params: dict) -> list:
        endpoint = url.rsplit("/", 1)[-1]
        if endpoint in self.missing:
            raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)
        if endpoint == "laps":
            return self.laps
        if endpoint == "stints":
            return self.stints
        return {
            "meetings": MEETINGS,
            "sessions": SESSIONS,
            "weather": WEATHER,
            "race_control": MESSAGES,
            "intervals": INTERVALS,
        }[endpoint]


def test_schedule_skips_cancelled_and_sessionless_meetings() -> None:
    races = OpenF1Source(fetch=FakeApi()).schedule(2024)
    assert [(race.round_number, race.event, race.date) for race in races] == [
        (1, "First Grand Prix", "2024-03-02"),
        (2, "Second Grand Prix", "2024-03-09"),
    ]


def test_load_builds_fastf1_shaped_tables() -> None:
    tables = OpenF1Source(fetch=FakeApi()).load(Race(2024, 1, "First Grand Prix", "2024-03-02"))
    rows = list(csv.DictReader(io.StringIO(tables["laps.csv"])))
    assert list(rows[0]) == [
        "DriverNumber",
        "LapNumber",
        "Time",
        "LapTime",
        "Stint",
        "Compound",
        "TyreLife",
        "PitInTime",
        "PitOutTime",
        "TrackStatus",
        "IsAccurate",
        "FastF1Generated",
        "Deleted",
    ]
    summary = [
        (row["Time"], row["LapTime"], row["Stint"], row["Compound"], row["TyreLife"])
        for row in rows
    ]
    assert summary == [
        ("0:01:00.000", "0:01:30.000", "1", "SOFT", "0"),
        ("0:02:30.000", "0:01:30.000", "1", "SOFT", "1"),
        ("0:04:00.000", "0:01:30.000", "2", "HARD", "2"),
        ("0:05:30.000", "0:01:40.000", "2", "HARD", "3"),
        ("0:07:10.000", "0:01:35.000", "2", "HARD", "4"),
    ]
    assert [row["TrackStatus"] for row in rows] == ["1", "2", "4", "4", "1"]
    assert rows[1]["PitInTime"] == "0:02:30.000"
    assert rows[2]["PitOutTime"] == "0:04:00.000"
    assert elapsed_seconds(rows[0]["LapTime"]) == 90.0
    weather = list(csv.DictReader(io.StringIO(tables["weather_data.csv"])))
    assert [(row["Time"], row["TrackTemp"]) for row in weather] == [
        ("0:01:00.000", "40.0"),
        ("0:06:00.000", "41.5"),
    ]
    assert "race_control_messages.csv" in tables


def test_prepared_laps_exclude_pit_and_caution_laps() -> None:
    tables = OpenF1Source(fetch=FakeApi()).load(Race(2024, 1, "First Grand Prix", "2024-03-02"))
    rows = list(csv.DictReader(io.StringIO(tables["laps.csv"])))
    assert [prepare_lap(row).exclusions for row in rows] == [
        (),
        ("pit_in", "non_green_or_unknown"),
        ("pit_out", "non_green_or_unknown"),
        ("non_green_or_unknown",),
        (),
    ]


def test_missing_optional_tables_do_not_block_collection() -> None:
    api = FakeApi()
    api.missing = frozenset({"weather", "race_control", "intervals"})
    tables = OpenF1Source(fetch=api).load(Race(2024, 1, "First Grand Prix", "2024-03-02"))
    assert set(tables) == {"laps.csv"}


def test_lap_without_duration_or_stint_stays_marked() -> None:
    laps = [_lap(1, "15:01:00", None)]
    text = build_laps_csv(laps, [], [], datetime.fromisoformat(SESSION_START))
    (row,) = csv.DictReader(io.StringIO(text))
    assert (row["LapTime"], row["Stint"], row["TyreLife"]) == ("", "", "")
    assert {"missing_or_invalid_time", "missing_tyre_metadata"} <= set(prepare_lap(row).exclusions)


def test_load_requires_lap_data() -> None:
    api = FakeApi()
    api.laps = []
    with pytest.raises(ValueError, match="No lap data"):
        OpenF1Source(fetch=api).load(Race(2024, 1, "First Grand Prix", "2024-03-02"))


def test_truncated_laps_are_rejected() -> None:
    api = FakeApi()
    api.laps = LAPS[:1]
    with pytest.raises(ValueError, match="Incomplete lap data"):
        OpenF1Source(fetch=api).load(Race(2024, 1, "First Grand Prix", "2024-03-02"))


def test_phantom_stint_beyond_laps_creates_no_pit_marks() -> None:
    api = FakeApi()
    api.stints = STINTS + [
        {
            "driver_number": 1,
            "stint_number": 3,
            "lap_start": 6,
            "lap_end": 6,
            "compound": "MEDIUM",
            "tyre_age_at_start": 0,
        }
    ]
    tables = OpenF1Source(fetch=api).load(Race(2024, 1, "First Grand Prix", "2024-03-02"))
    rows = list(csv.DictReader(io.StringIO(tables["laps.csv"])))
    assert (rows[4]["PitInTime"], rows[4]["PitOutTime"]) == ("", "")


def test_lap_without_timestamp_is_kept_and_marked() -> None:
    api = FakeApi()
    api.laps = LAPS + [
        {
            "driver_number": 2,
            "lap_number": 1,
            "date_start": None,
            "lap_duration": None,
            "is_pit_out_lap": False,
        }
    ]
    tables = OpenF1Source(fetch=api).load(Race(2024, 1, "First Grand Prix", "2024-03-02"))
    rows = list(csv.DictReader(io.StringIO(tables["laps.csv"])))
    (extra,) = [row for row in rows if row["DriverNumber"] == "2"]
    assert (extra["Time"], extra["LapTime"], extra["TrackStatus"]) == ("", "", "0")
    assert {"missing_or_invalid_time", "missing_tyre_metadata", "non_green_or_unknown"} <= set(
        prepare_lap(extra).exclusions
    )

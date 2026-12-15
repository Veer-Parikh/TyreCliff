from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from tyrecliff.ingest.openf1_source import OpenF1Source
from tyrecliff.pipeline.ingestion import Race, collect

LAPS = (
    "DriverNumber,LapNumber,LapTime,Stint,Compound,TyreLife,PitInTime,PitOutTime,TrackStatus\n"
    "44,1,0 days 00:01:31,1,MEDIUM,1,,,1\n"
    "44,2,0 days 00:01:30,1,MEDIUM,2,,,1\n"
)


class FixtureSource:
    version = "fixture"

    def __init__(self) -> None:
        self.loads = 0

    def schedule(self, season: int) -> list[Race]:
        return [Race(season, n, f"Race {n}", "2024-03-01") for n in (1, 2)]

    def load(self, race: Race) -> dict[str, str]:
        self.loads += 1
        if race.round_number == 2:
            raise OSError("timing unavailable")
        return {"laps.csv": LAPS}


def test_pilot_reuses_snapshot(tmp_path: Path) -> None:
    source = FixtureSource()
    first = collect(source, tmp_path, [2024], 1)
    second = collect(source, tmp_path, [2024], 1)
    assert source.loads == 1
    assert first["races"][0]["status"] == "collected"
    snapshot = second["races"][0]
    assert snapshot["status"] == "cached"
    assert snapshot["coverage"]["drivers"] == {"44": 2}
    assert "weather_data.csv" in snapshot["missing_tables"]
    with ZipFile(tmp_path / snapshot["path"]) as archive:
        assert archive.read("laps.csv").decode() == LAPS


def test_partial_calendar_and_failed_race_are_reported(tmp_path: Path) -> None:
    source = FixtureSource()
    with patch("tyrecliff.pipeline.ingestion.time.sleep"):
        report = collect(source, tmp_path, [2024], None)
    assert source.loads == 4
    assert [item["stage"] for item in report["failures"]] == ["schedule", "race"]
    assert report["coverage"][2024]["snapshot_races"] == 1
    assert (tmp_path / "manifest-2024.json").exists()


def test_duplicate_laps_cannot_publish_snapshot(tmp_path: Path) -> None:
    source = FixtureSource()
    duplicate_laps = LAPS + LAPS.splitlines()[1] + "\n"
    with patch.object(source, "load", return_value={"laps.csv": duplicate_laps}):
        report = collect(source, tmp_path, [2024], 1)
    assert "Duplicate lap key" in report["failures"][0]["error"]
    assert not list(tmp_path.rglob("*.zip"))


OPENF1_MEETINGS = [
    {
        "meeting_key": 7,
        "meeting_name": "Race A",
        "date_start": "2024-03-02T15:00:00+00:00",
        "is_cancelled": False,
    }
]
OPENF1_SESSIONS = [
    {
        "meeting_key": 7,
        "session_key": 70,
        "session_name": "Race",
        "date_start": "2024-03-02T15:00:00+00:00",
    }
]
OPENF1_DATA = {
    "meetings": OPENF1_MEETINGS,
    "sessions": OPENF1_SESSIONS,
    "intervals": [
        {
            "date": "2024-03-02T15:01:00+00:00",
            "driver_number": 44,
            "interval": 1.2,
            "gap_to_leader": 10.0,
        },
    ],
    "laps": [
        {
            "driver_number": 44,
            "lap_number": 1,
            "date_start": "2024-03-02T15:01:00+00:00",
            "lap_duration": 91.0,
            "is_pit_out_lap": False,
        }
    ],
    "stints": [
        {
            "driver_number": 44,
            "stint_number": 1,
            "lap_start": 1,
            "lap_end": 1,
            "compound": "MEDIUM",
            "tyre_age_at_start": 0,
        }
    ],
    "weather": [],
    "race_control": [],
}


def _openf1_fetch(url: str, params: dict) -> list:
    return OPENF1_DATA[url.rsplit("/", 1)[-1]]


def test_openf1_source_publishes_and_reuses_snapshots(tmp_path: Path) -> None:
    source = OpenF1Source(fetch=_openf1_fetch)
    first = collect(source, tmp_path, [2024], 1)
    second = collect(source, tmp_path, [2024], 1)
    assert first["source_version"] == "openf1/1"
    assert first["races"][0]["status"] == "collected"
    assert second["races"][0]["status"] == "cached"
    with ZipFile(tmp_path / second["races"][0]["path"]) as archive:
        assert "MEDIUM" in archive.read("laps.csv").decode()

from tyrecliff.features.windows import build_windows
from tyrecliff.prep.laps import Lap, prepare_lap


def test_lap_exclusions_and_duration() -> None:
    lap = prepare_lap(
        {
            "DriverNumber": "44",
            "LapNumber": "6.0",
            "Stint": "1",
            "Compound": "soft",
            "TyreLife": "6",
            "LapTime": "0 days 00:01:30.123000",
            "TrackStatus": "41",
            "PitOutTime": "0 days 00:00:30",
            "PitInTime": "",
            "IsAccurate": "False",
        }
    )
    assert lap.seconds == 90.123
    assert lap.number == 6
    assert lap.exclusions == ("pit_out", "non_green_or_unknown", "inaccurate")


def test_windows_stop_at_lap_gap_and_stint_change() -> None:
    laps = [Lap("44", number, 1, "SOFT", number, 90.0, ()) for number in range(1, 6)]
    laps.extend(Lap("44", number, 1, "SOFT", number, 94.0, ()) for number in range(7, 12))
    laps.append(Lap("44", 12, 2, "MEDIUM", 1, 88.0, ()))
    windows = build_windows(laps)
    assert [window["cutoff_lap"] for window in windows] == [5, 11]
    assert all(window["target_seconds"] == [] for window in windows)
    assert all(window["cliff_status"] == "censored" for window in windows)

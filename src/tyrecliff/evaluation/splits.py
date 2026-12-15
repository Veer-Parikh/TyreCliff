from collections import defaultdict
from statistics import mean


def race_splits(races: list[dict]) -> dict[str, str]:
    seasons = sorted({race["season"] for race in races})
    if len(seasons) < 3:
        raise ValueError("Need at least three seasons for chronological train/validation/test")
    assignments = {}
    for race in races:
        key = race_id(race)
        if key in assignments:
            raise ValueError(f"Duplicate race in split: {key}")
        season = race["season"]
        if season == seasons[-1]:
            partition = "test"
        elif season == seasons[-2]:
            partition = "validation"
        else:
            partition = "train"
        assignments[key] = partition
    return assignments


def race_id(race: dict) -> str:
    return f"{race['season']}/{race['round_number']}"


def fit_pace_offsets(training_laps: list[tuple[str, str, float]]) -> dict:
    if not training_laps:
        raise ValueError("No eligible training laps for pace normalization")
    tracks: dict[str, list[float]] = defaultdict(list)
    for track, _, seconds in training_laps:
        tracks[track].append(seconds)
    track_means = {track: mean(times) for track, times in tracks.items()}
    drivers: dict[str, list[float]] = defaultdict(list)
    for track, driver, seconds in training_laps:
        drivers[driver].append(seconds - track_means[track])
    return {
        "global_mean": mean(seconds for _, _, seconds in training_laps),
        "tracks": track_means,
        "driver_residuals": {driver: mean(residuals) for driver, residuals in drivers.items()},
    }


def pace_offset(offsets: dict, track: str, driver: str) -> float:
    return offsets["tracks"].get(track, offsets["global_mean"]) + offsets["driver_residuals"].get(
        driver, 0.0
    )

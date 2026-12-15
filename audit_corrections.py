"""Re-derive the three headline numbers challenged in the 2026-12-15 review.

1. Fresh-tyre gain at real stops, difference-in-differences against rivals who
   did not stop in the same lap window (the report assumed 0.0 s).
2. Share of observed 2025 (test-split) cliffs that recover on the same tyres
   within five laps, and share that are driver-specific and do not recover.
3. Worn-tyre degradation slope per season, the honest default for a simulator
   old-tyre branch that continues degrading past the forecast horizon.

Eligibility matches tyrecliff.prep.laps: green flag only, no pit in/out laps,
valid times, accurate, not generated or deleted, tyre metadata present.
Run: .venv/Scripts/python.exe audit_corrections.py
"""

import csv
import io
import json
import re
import sys
from glob import glob
from statistics import mean, median
from zipfile import ZipFile

from tyrecliff.features.windows import CLIFF_SECONDS, cliff_onset

DURATION = re.compile(r"(?:(\d+) days )?(\d+):([0-5]\d):([0-5]\d(?:\.\d+)?)")


def seconds(value):
    match = DURATION.fullmatch((value or "").strip())
    if not match:
        return None
    days, hours, minutes, rest = match.groups()
    return int(days or 0) * 86400 + int(hours) * 3600 + int(minutes) * 60 + float(rest)


def integer(value):
    value = (value or "").strip()
    return int(value) if value.isdigit() else None


def eligible(row):
    if row["TrackStatus"].strip() != "1":
        return False
    if row["PitInTime"].strip() or row["PitOutTime"].strip():
        return False
    if seconds(row["LapTime"]) is None:
        return False
    if row["IsAccurate"].strip().lower() == "false":
        return False
    if row["FastF1Generated"].strip().lower() == "true":
        return False
    if row["Deleted"].strip().lower() == "true":
        return False
    if integer(row["Stint"]) is None or integer(row["TyreLife"]) is None:
        return False
    return True


def load_race(path):
    """Return ({driver: [(lap, stint, age, seconds)]}, caution lap numbers)."""
    with ZipFile(path) as archive:
        rows = list(csv.DictReader(io.StringIO(archive.read("laps.csv").decode("utf-8"))))
    drivers = {}
    caution = set()
    for row in rows:
        driver = row["DriverNumber"].strip()
        lap = integer(row["LapNumber"])
        stint = integer(row["Stint"])
        if row["TrackStatus"].strip() != "1":
            caution.add(lap)
        if not driver or lap is None or stint is None or not eligible(row):
            continue
        drivers.setdefault(driver, []).append(
            (lap, stint, integer(row["TyreLife"]), seconds(row["LapTime"]))
        )
    for laps in drivers.values():
        laps.sort()
    return drivers, caution


def load_seasons():
    seasons = {}
    for path in sorted(glob("data/raw/*/*.zip")):
        season = path.split("\\")[1] if "\\" in path else path.split("/")[2]
        drivers, caution = load_race(path)
        seasons.setdefault(season, []).append({"drivers": drivers, "caution": caution})
    return seasons


def segments(laps):
    """Contiguous same-stint runs of eligible laps."""
    out = []
    current = []
    for lap in laps:
        if current and (lap[0] != current[-1][0] + 1 or lap[1] != current[-1][1]):
            out.append(current)
            current = []
        current.append(lap)
    if current:
        out.append(current)
    return out


def window_mean(laps, first, last):
    values = [seconds for lap, _, _, seconds in laps if first <= lap <= last]
    return mean(values) if len(values) == last - first + 1 else None


def tyre_gains(seasons):
    """Per-stop difference-in-differences fresh-tyre gain, by season."""
    gains = {season: [] for season in seasons}
    skipped = 0
    for season, races in seasons.items():
        for race in races:
            drivers = race["drivers"]
            caution = race["caution"]
            for driver, laps in drivers.items():
                stints = {}
                for lap, stint, _, _ in laps:
                    stints.setdefault(stint, []).append(lap)
                ordered = sorted(stints)
                for stint, nxt in zip(ordered, ordered[1:]):
                    if nxt != stint + 1:
                        continue
                    stop_lap = max(stints[stint])
                    after = stints[nxt][0]
                    if not 2 <= after - stop_lap <= 5:
                        continue  # stopover and pit-out laps are excluded from eligibility
                    if any(lap in caution for lap in range(stop_lap - 2, after + 4)):
                        continue  # caution laps contaminate both windows
                    old = window_mean(laps, stop_lap - 2, stop_lap)
                    new = window_mean(laps, after + 1, after + 3)
                    if old is None or new is None:
                        continue
                    rivals = []
                    for other_driver, other_laps in drivers.items():
                        if other_driver == driver:
                            continue
                        rival_stints = {lap: stint for lap, stint, _, _ in other_laps}
                        before_stint = rival_stints.get(stop_lap)
                        after_stint = rival_stints.get(after)
                        if before_stint is None or after_stint is None:
                            continue  # rival not on a clean lap inside the window
                        if before_stint != after_stint:
                            continue  # rival stopped inside the window
                        rival_old = window_mean(other_laps, stop_lap - 2, stop_lap)
                        rival_new = window_mean(other_laps, after + 1, after + 3)
                        if rival_old is not None and rival_new is not None:
                            rivals.append(rival_old - rival_new)
                    if len(rivals) < 5:
                        skipped += 1
                        continue
                    gains[season].append((old - new) - mean(rivals))
    return gains, skipped


def slowed_in_window(laps, first, last, threshold_extra=CLIFF_SECONDS):
    """True when two consecutive laps exceed the driver's own median + extra."""
    times = [seconds for lap, _, _, seconds in laps]
    laps_in = [lap for lap, _, _, _ in laps]
    if len(times) < 5:
        return False
    baseline = median(times)
    hits = [
        index
        for index in range(len(laps_in) - 1)
        if first <= laps_in[index] <= last and times[index] >= baseline + threshold_extra
    ]
    return any(right == left + 1 for left, right in zip(hits, hits[1:]))


def cliff_recovery(seasons):
    """Observed 2025 cliffs: recovery and driver-specific shares."""
    observed = recovered = not_recovered = no_followup = 0
    persistent_specific = 0
    for path in sorted(glob("data/raw/2025/*.zip")):
        race, _ = load_race(path)
        windows = []
        for driver, laps in race.items():
            for segment in segments(laps):
                for index in range(4, len(segment)):
                    history = [seconds for _, _, _, seconds in segment[index - 4 : index + 1]]
                    future = segment[index + 1 : index + 4]
                    onset = cliff_onset(
                        history, [seconds for _, _, _, seconds in future], CLIFF_SECONDS
                    )
                    if onset is not None:
                        windows.append(
                            (driver, segment, segment[index][0] + onset, median(history))
                        )
        for driver, segment, cliff_lap, baseline in windows:
            observed += 1
            followup = [
                seconds
                for lap, _, _, seconds in segment
                if cliff_lap < lap <= cliff_lap + 5
            ]
            if not followup:
                no_followup += 1
                continue
            did_recover = any(seconds <= baseline + 0.5 for seconds in followup)
            if did_recover:
                recovered += 1
                continue
            not_recovered += 1
            specific = not any(
                other_driver != driver
                and slowed_in_window(other_laps, cliff_lap, cliff_lap + 2)
                for other_driver, other_laps in race.items()
            )
            if specific:
                persistent_specific += 1
    return {
        "observed": observed,
        "recovered": recovered,
        "not_recovered": not_recovered,
        "no_followup_laps": no_followup,
        "persistent_and_driver_specific": persistent_specific,
    }


def worn_degradation(seasons):
    """Median least-squares slope of lap time on tyre age for worn tyres (age >= 12)."""
    out = {}
    for season, races in seasons.items():
        slopes = []
        for race in races:
            for laps in race["drivers"].values():
                for segment in segments(laps):
                    worn = [(age, seconds) for _, _, age, seconds in segment if age >= 12]
                    if len(worn) < 6:
                        continue
                    ages = [age for age, _ in worn]
                    times = [seconds for _, seconds in worn]
                    age_mean = mean(ages)
                    time_mean = mean(times)
                    denominator = sum((age - age_mean) ** 2 for age in ages)
                    if denominator == 0:
                        continue
                    slope = (
                        sum((age - age_mean) * (seconds - time_mean) for age, seconds in worn)
                        / denominator
                    )
                    slopes.append(slope)
        out[season] = sorted(slopes)
    return out


def summarize(values):
    if not values:
        return {"n": 0}
    ordered = sorted(values)
    def quantile(fraction):
        return ordered[min(len(ordered) - 1, int(fraction * len(ordered)))]
    return {
        "n": len(ordered),
        "median": round(median(ordered), 3),
        "mean": round(mean(ordered), 3),
        "p25": round(quantile(0.25), 3),
        "p75": round(quantile(0.75), 3),
    }


def strategy_correction(gains):
    """Replay the frozen cases with the measured fresh-tyre gain instead of zero."""
    from pathlib import Path

    from tyrecliff.models.baselines import last_value, linear_trend
    from tyrecliff.pipeline.strategy import replay_case

    dataset = json.loads(Path("data/processed/dataset.json").read_text(encoding="utf-8"))
    cases = json.loads(Path("artifacts/pit-strategy-cases.json").read_text(encoding="utf-8"))
    medians = {season: summarize(values)["median"] for season, values in gains.items()}
    rows = []
    for case in cases["cases"]:
        season = case["race_id"].split("/")[0]
        gain = medians.get(season)
        if gain is None:
            continue
        corrected = dict(case)
        corrected["fresh_tyre"] = dict(
            case["fresh_tyre"], first_lap_seconds=case["fresh_tyre"]["first_lap_seconds"] - gain
        )
        row = {"case": case["name"], "measured_gain": gain, "frozen": {}, "corrected": {}}
        for label, scenario in (("frozen", case), ("corrected", corrected)):
            for name, forecaster in (("linear", linear_trend), ("last", last_value)):
                runs = replay_case(dataset, scenario, forecaster)
                row[label][name] = {
                    str(loss): (
                        "stay"
                        if replay.recommended.stop_lap is None
                        else replay.recommended.stop_lap
                    )
                    for loss, replay in runs.items()
                }
        rows.append(row)
    return rows


def cliff_rescore():
    """Re-score detection treating recovered same-tyre slowdowns as negatives."""
    from pathlib import Path

    from tyrecliff.evaluation.comparison import compare_cliffs

    dataset = json.loads(Path("data/processed/dataset.json").read_text(encoding="utf-8"))
    comparison = json.loads(Path("artifacts/comparison.json").read_text(encoding="utf-8"))
    races = {}
    for path in sorted(glob("data/raw/2025/*.zip")):
        drivers, _ = load_race(path)
        races[int(path.split("round-")[1].split("-")[0])] = drivers

    def recovered(window):
        laps = races[int(window["race_id"].split("/")[1])].get(window["driver"], [])
        cliff_lap = window["cutoff_lap"] + window["cliff_onset"]
        baseline = median(window["history_seconds"])
        return any(
            seconds <= baseline + 0.5
            for lap, lap_stint, _, seconds in laps
            if lap_stint == window["stint"] and cliff_lap < lap <= cliff_lap + 5
        )

    corrected = {key: value for key, value in dataset.items() if key != "windows"}
    corrected["windows"] = []
    demoted = 0
    for window in dataset["windows"]:
        if (
            window["split"] != "train"
            and window["cliff_status"] == "observed"
            and recovered(window)
        ):
            demoted += 1
            window = dict(window, cliff_status="recovered", cliff_onset=None)
        corrected["windows"].append(window)
    models = tuple(sorted({row["model"] for row in comparison["metrics"]}))
    results = compare_cliffs(corrected, comparison["predictions"], models)

    def totals_from(rows):
        out = {}
        for row in rows:
            if row["split"] != "test":
                continue
            total = out.setdefault(
                row["model"],
                {
                    "observed": 0,
                    "matched": 0,
                    "missed": 0,
                    "false_alarm": 0,
                    "onset_weighted": 0.0,
                },
            )
            for name in ("observed", "matched", "missed", "false_alarm"):
                total[name] += row[name]
            if row["matched"] and row["onset_mae_laps"] is not None:
                total["onset_weighted"] += row["onset_mae_laps"] * row["matched"]
        return {
            model: {
                **counts,
                "onset_mae_laps": round(counts["onset_weighted"] / counts["matched"], 3)
                if counts["matched"]
                else None,
            }
            for model, counts in out.items()
        }

    new = totals_from(results)
    old = totals_from(comparison["cliffs"])
    return {
        "demoted_recovered_windows": demoted,
        "models": {
            model: {"persistent_labels": new[model], "original_labels": old[model]}
            for model in models
        },
    }


def main():
    seasons = load_seasons()
    gains, skipped = tyre_gains(seasons)
    report = {
        "fresh_tyre_gain_diD": {season: summarize(values) for season, values in gains.items()},
        "stops_skipped_too_few_rivals": skipped,
        "cliff_recovery_2025": cliff_recovery(seasons),
        "worn_degradation_slope_s_per_lap": {
            season: summarize(values) for season, values in worn_degradation(seasons).items()
        },
        "strategy_correction": strategy_correction(gains),
        "cliff_rescore_persistent": cliff_rescore(),
    }
    sys.stdout.write(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
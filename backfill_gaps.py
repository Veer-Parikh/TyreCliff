"""Patch collected race zips with gap-to-car-ahead data from the OpenF1 intervals feed.

For every race zip missing gaps.csv, fetch the session's interval rows, join them
to laps by the elapsed-time timeline (an interval row belongs to the lap whose
start precedes its timestamp), and write gaps.csv into the zip with the gap to
the car ahead at each lap start. Zips that already carry gaps.csv are left
untouched, so reruns are cheap.

Run: .venv/Scripts/python.exe backfill_gaps.py
"""

import csv
import io
import json
import re
import sys
from datetime import datetime
from glob import glob
from zipfile import ZipFile

from tyrecliff.ingest.openf1_source import OpenF1Source
from tyrecliff.pipeline.ingestion import Race

ELAPSED = re.compile(r"(?:(\d+) days )?(\d+):([0-5]\d):([0-5]\d(?:\.\d+)?)")


def elapsed_seconds(value):
    match = ELAPSED.fullmatch((value or "").strip())
    if not match:
        return None
    days, hours, minutes, rest = match.groups()
    return int(days or 0) * 86400 + int(hours) * 3600 + int(minutes) * 60 + float(rest)


def join_gaps(lap_rows, interval_rows, session_start):
    """Map (driver, lap) to the interval and gap-to-leader at the lap start."""
    by_driver: dict[int, list[tuple[float, float, float]]] = {}
    for row in interval_rows:
        timestamp = row.get("date")
        if timestamp is None:
            continue
        delta = (datetime.fromisoformat(timestamp) - session_start).total_seconds()
        try:
            interval = float(row["interval"])
            leader = float(row["gap_to_leader"])
        except (KeyError, TypeError, ValueError):
            continue  # lapped-car rows carry "+1 LAP" instead of seconds
        by_driver.setdefault(int(row["driver_number"]), []).append(
            (delta, interval, leader)
        )
    for rows in by_driver.values():
        rows.sort()
    laps: dict[int, list[tuple[float, int]]] = {}
    for row in lap_rows:
        start = elapsed_seconds(row["Time"])
        if start is None:
            continue
        laps.setdefault(int(row["DriverNumber"]), []).append(
            (start, int(row["LapNumber"]))
        )
    gaps = []
    for driver, driver_laps in laps.items():
        driver_laps.sort()
        rows = by_driver.get(driver, [])
        for index, (start, lap) in enumerate(driver_laps):
            end = driver_laps[index + 1][0] if index + 1 < len(driver_laps) else start + 600
            match = next((row for row in rows if start <= row[0] < end), None)
            if match is not None:
                gaps.append((driver, lap, match[1], match[2]))
    return gaps


def patch_zip(path, gaps):
    buffer = io.BytesIO()
    with ZipFile(path) as original:
        entries = [(info, original.read(info.filename)) for info in original.infolist()]
    rows = ["DriverNumber,LapNumber,Interval,GapToLeader"]
    rows.extend(
        f"{driver},{lap},{interval:.3f},{leader:.3f}"
        for driver, lap, interval, leader in gaps
    )
    with ZipFile(buffer, "w") as patched:
        for info, payload in entries:
            patched.writestr(info, payload)
        patched.writestr("gaps.csv", "\n".join(rows) + "\n")
    with open(path, "wb") as target:
        target.write(buffer.getvalue())


def main():
    source = OpenF1Source()
    patched = skipped = failed = 0
    for path in sorted(glob("data/raw/*/*.zip")):
        with ZipFile(path) as archive:
            if "gaps.csv" in archive.namelist():
                skipped += 1
                continue
            metadata = json.loads(archive.read("metadata.json"))
            lap_rows = list(csv.DictReader(io.StringIO(archive.read("laps.csv").decode())))
        race = Race(
            **{key: value for key, value in metadata["race"].items() if key != "session"}
        )
        fetched = source.fetch_intervals(race)
        if fetched is None:
            failed += 1
            sys.stdout.write(f"no-intervals {path}\n")
            continue
        interval_rows, session_start = fetched
        gaps = join_gaps(lap_rows, interval_rows, session_start)
        if not gaps:
            failed += 1
            sys.stdout.write(f"empty-join {path}\n")
            continue
        patch_zip(path, gaps)
        patched += 1
        sys.stdout.write(f"patched {path} gaps={len(gaps)}\n")
    sys.stdout.write(json.dumps({"patched": patched, "skipped": skipped, "failed": failed}) + "\n")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
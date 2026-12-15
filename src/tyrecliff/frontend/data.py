"""Cached read-only loaders for the frontend.

Loaders return shared objects (``st.cache_resource``): callers must not mutate
returned dicts or DataFrames. Missing pipeline outputs raise
:class:`ArtifactsMissing` with rerun instructions.
"""

import csv
import io
import json
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = ROOT / "data"
ARTIFACTS = ROOT / "artifacts"
RAW_DIR = DATA_DIR / "raw"


class ArtifactsMissing(FileNotFoundError):
    """Raised when the pipeline outputs the frontend needs are absent."""


def _require(path: Path) -> Path:
    if not path.is_file():
        raise ArtifactsMissing(
            f"`{path.relative_to(ROOT)}` is missing. Run the pipeline first "
            "(collect, prepare, baseline, recurrent, compare) — see docs/runbooks."
        )
    return path


def dataset_path() -> Path:
    return _require(DATA_DIR / "processed" / "dataset.json")


def comparison_path() -> Path:
    return _require(ARTIFACTS / "comparison.json")


def manifest_path() -> Path:
    candidates = sorted(
        path for path in RAW_DIR.glob("manifest-*.json") if "-round-" not in path.name
    )
    if not candidates:
        raise ArtifactsMissing("No full-season collection manifest under data/raw.")
    return candidates[-1]


@st.cache_resource
def load_dataset() -> dict:
    return json.loads(dataset_path().read_text(encoding="utf-8"))


@st.cache_resource
def load_comparison() -> dict:
    return json.loads(comparison_path().read_text(encoding="utf-8"))


@st.cache_resource
def load_manifest() -> dict:
    return json.loads(manifest_path().read_text(encoding="utf-8"))


@st.cache_resource
def load_cases() -> dict:
    return json.loads(_require(ARTIFACTS / "pit-strategy-cases.json").read_text(encoding="utf-8"))


@st.cache_resource
def prediction_frame() -> pd.DataFrame:
    return pd.DataFrame(load_comparison()["predictions"])


@st.cache_data
def race_snapshot(race_id: str) -> dict:
    """Raw laps and weather rows for one collected race ZIP."""
    entry = next(
        (
            row
            for row in load_manifest()["races"]
            if f"{row['race']['season']}/{row['race']['round_number']}" == race_id
        ),
        None,
    )
    if entry is None:
        raise ArtifactsMissing(f"No snapshot recorded for race {race_id}")
    with ZipFile(_require(RAW_DIR / entry["path"])) as archive:
        laps_text = archive.read("laps.csv").decode("utf-8")
        weather_text = (
            archive.read("weather_data.csv").decode("utf-8")
            if "weather_data.csv" in archive.namelist()
            else ""
        )
    return {
        "laps": list(csv.DictReader(io.StringIO(laps_text))),
        "weather": weather_text,
    }


# --- derived helpers (plain functions over the cached dataset) ----------------


def race_labels() -> dict[str, str]:
    """Race id -> display label with event name and split."""
    splits = load_dataset()["splits"]
    labels = {}
    for row in load_manifest()["races"]:
        race = row["race"]
        race_id = f"{race['season']}/{race['round_number']}"
        labels[race_id] = (
            f"{race['season']} · R{race['round_number']:02d} · {race['event']}"
            f" · {splits.get(race_id, '?')}"
        )
    return dict(sorted(labels.items()))


def race_laps(dataset: dict, race_id: str) -> list[dict]:
    return [lap for lap in dataset["laps"] if lap["race_id"] == race_id]


def race_windows(dataset: dict, race_id: str) -> list[dict]:
    return [window for window in dataset["windows"] if window["race_id"] == race_id]


def race_distance(dataset: dict, race_id: str) -> int:
    return max((lap["number"] for lap in race_laps(dataset, race_id)), default=0)


def eligible_laps(dataset: dict, race_id: str, driver: str) -> list[dict]:
    return [
        lap
        for lap in race_laps(dataset, race_id)
        if lap["driver"] == driver and not lap["exclusions"] and lap["seconds"] is not None
    ]


def recorded_stop(dataset: dict, race_id: str, driver: str, cutoff: int) -> int | None:
    """First true pit stop after the cutoff: the end of any stint except the
    driver's last, since the final stint ends at the finish."""
    distance = race_distance(dataset, race_id)
    stints: dict[int, list[int]] = defaultdict(list)
    for lap in eligible_laps(dataset, race_id, driver):
        stints[lap["stint"]].append(lap["number"])
    if not stints:
        return None
    ends = [max(numbers) for _stint, numbers in sorted(stints.items())]
    stops = [end for end in ends[:-1] if cutoff < end <= distance]
    return stops[0] if stops else None

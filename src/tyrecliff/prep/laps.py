import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

_DURATION = re.compile(r"(?:(\d+) days )?(\d+):([0-5]\d):([0-5]\d(?:\.\d+)?)")


@dataclass(frozen=True)
class Lap:
    driver: str
    number: int
    stint: int | None
    compound: str
    tyre_age: int | None
    seconds: float | None
    exclusions: tuple[str, ...]


def _integer(value: str, minimum: int = 1) -> int | None:
    try:
        number = Decimal(value)
    except InvalidOperation:
        return None
    if number.is_finite() and number >= minimum and number == number.to_integral_value():
        return int(number)
    return None


def elapsed_seconds(value: str | None) -> float | None:
    match = _DURATION.fullmatch(value or "")
    if not match:
        return None
    days, hours, minutes, seconds = match.groups()
    return int(days or 0) * 86400 + int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def prepare_lap(row: dict[str, str]) -> Lap:
    driver = row["DriverNumber"].strip()
    number = _integer(row["LapNumber"])
    if not driver or number is None:
        raise ValueError("Lap identity requires a driver number and a positive integer lap")
    stint = _integer(row["Stint"])
    tyre_age = _integer(row["TyreLife"], minimum=0)
    compound = row["Compound"].strip().upper()
    seconds = elapsed_seconds(row["LapTime"]) or None
    status = row["TrackStatus"].strip()
    exclusions = []
    if row["PitInTime"].strip():
        exclusions.append("pit_in")
    if row["PitOutTime"].strip():
        exclusions.append("pit_out")
    if status != "1":
        exclusions.append("non_green_or_unknown")
    if seconds is None:
        exclusions.append("missing_or_invalid_time")
    if stint is None or tyre_age is None or compound in {"", "UNKNOWN"}:
        exclusions.append("missing_tyre_metadata")
    if row.get("IsAccurate", "").strip().lower() == "false":
        exclusions.append("inaccurate")
    if row.get("FastF1Generated", "").strip().lower() == "true":
        exclusions.append("generated")
    if row.get("Deleted", "").strip().lower() == "true":
        exclusions.append("deleted")
    return Lap(driver, number, stint, compound, tyre_age, seconds, tuple(exclusions))

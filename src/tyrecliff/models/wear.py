"""Additive lap-time decomposition with two-way fixed effects.

Lap times carry two level effects that are not the tyre's: the cell level of
each (race, lap) — fuel burn-off, track evolution, weather — and the pace level
of each driver-race. Both are removed by alternating centering within cells and
within driver-races, which is the least-squares solution of the two-way fixed
effects model. What remains identified is driver- and tyre-specific: a
per-compound intercept and piecewise-linear wear curve over tyre age, plus
explicit warm-up penalties on the first two laps of a stint. Dirty-air flags
from gap-to-car-ahead data enter as nuisance columns so pack-running does not
bias the curves; they are excluded from prediction because traffic at a horizon
is not forecastable — the history level absorbs the current state. The
per-window pace level is not modeled; predictions take it from the observed
history at the cutoff. Uncertainty comes from race-level bootstrap replicates
refitting the curves.
"""

from collections import Counter
from dataclasses import dataclass, replace

import numpy as np

KNOT_AGES = (4, 8, 12, 16, 20, 25, 30, 40)
WARMUP_AGES = (1, 2)
TRAFFIC_COLUMNS = ("dirty_air", "very_close")
MIN_COMPOUND_LAPS = 500
RHO_GRID = (0.0, 0.25, 0.5, 0.75, 1.0)


_BASIS_CACHE: dict = {}


def wear_basis(age, knot_ages: tuple[int, ...] = KNOT_AGES) -> np.ndarray:
    """Piecewise-linear basis: a linear age term plus one hinge per knot.

    Scalar ages return a single row; sequences return one row per age. Scalar
    rows are cached: the evaluation path asks for the same bounded integer ages
    millions of times and rebuilding the hinge columns dominated its runtime.
    """
    ages = np.asarray(age, dtype=float)
    if ages.ndim == 0:
        key = (knot_ages, float(age))
        row = _BASIS_CACHE.get(key)
        if row is None:
            row = wear_basis([age], knot_ages)[0]
            _BASIS_CACHE[key] = row
        return row
    ages = np.atleast_1d(ages)
    columns = [ages]
    columns.extend(np.maximum(ages - knot, 0.0) for knot in knot_ages)
    return np.column_stack(columns)


def curve_value(wear_vector, age, knot_ages: tuple[int, ...] = KNOT_AGES) -> float:
    """Scalar piecewise-linear curve value at a single tyre age."""
    return float(np.asarray(wear_vector) @ wear_basis(age, knot_ages))


def curve_slope(
    wear_vector,
    age,
    knot_ages: tuple[int, ...] = KNOT_AGES,
    span: int = 5,
) -> float:
    """Secant slope of the wear curve over [age, age+span], capped at the last knot."""
    end = min(age + span, knot_ages[-1])
    if end <= age:
        return 0.0
    value = curve_value(wear_vector, end, knot_ages) - curve_value(wear_vector, age, knot_ages)
    return value / (end - age)


def warmup_penalty(warmup, age) -> float:
    """Explicit warm-up penalty for the first two laps of a stint."""
    if age in WARMUP_AGES:
        return float(warmup[WARMUP_AGES.index(age)])
    return 0.0


@dataclass(frozen=True)
class WearModel:
    compounds: tuple[str, ...]
    knot_ages: tuple[int, ...]
    wear: dict
    intercepts: dict
    warmup: tuple
    traffic: tuple
    sigma: float
    recency: float

    def pace(self, compound: str, age: float) -> float:
        """Structured pace shape at one lap: level, curve and warm-up."""
        return (
            self.intercepts[compound]
            + curve_value(self.wear[compound], age, self.knot_ages)
            + warmup_penalty(self.warmup, age)
        )

    def with_recency(self, recency: float) -> "WearModel":
        return replace(self, recency=recency)


def modelled_compounds(rows, minimum_laps: int = MIN_COMPOUND_LAPS) -> tuple[str, ...]:
    counts = Counter(row["compound"] for row in rows)
    return tuple(sorted(name for name, count in counts.items() if count >= minimum_laps))


def _design(rows, compounds, knot_ages):
    curve_width = 1 + len(knot_ages)
    block = 1 + curve_width
    warmup_offset = len(compounds) * block
    traffic_offset = warmup_offset + len(WARMUP_AGES)
    width = traffic_offset + len(TRAFFIC_COLUMNS)
    design = np.zeros((len(rows), width))
    seconds = np.empty(len(rows))
    cells: dict = {}
    units: dict = {}
    for index, row in enumerate(rows):
        base = compounds.index(row["compound"]) * block
        design[index, base] = 1.0  # compound intercept
        design[index, base + 1 : base + block] = wear_basis(row["age"], knot_ages)
        if row["age"] in WARMUP_AGES:
            design[index, warmup_offset + WARMUP_AGES.index(row["age"])] = 1.0
        for column, name in enumerate(TRAFFIC_COLUMNS):
            if row.get(name):
                design[index, traffic_offset + column] = 1.0
        seconds[index] = row["seconds"]
        cells.setdefault(row["group"], []).append(index)
        units.setdefault(row["unit"], []).append(index)
    # Alternating projections onto the cell and driver-race mean-zero subspaces
    # converge to the two-way fixed-effects fit.
    for _ in range(8):
        for groups in (cells, units):
            for members in groups.values():
                indices = np.array(members)
                design[indices] -= design[indices].mean(axis=0)
                seconds[indices] -= seconds[indices].mean()
    return design, seconds


def fit(rows, knot_ages: tuple[int, ...] = KNOT_AGES, minimum_laps: int = MIN_COMPOUND_LAPS):
    """Least-squares fit on two-way-centered rows; returns model and coefficients."""
    compounds = modelled_compounds(rows, minimum_laps)
    modelled = [row for row in rows if row["compound"] in compounds]
    design, seconds = _design(modelled, compounds, knot_ages)
    coefficients, _, _, _ = np.linalg.lstsq(design, seconds, rcond=None)
    residuals = seconds - design @ coefficients
    scale = 1.4826 * float(np.median(np.abs(residuals)))
    keep = np.abs(residuals) <= 4.0 * scale
    coefficients, _, _, _ = np.linalg.lstsq(design[keep], seconds[keep], rcond=None)
    sigma = float((seconds[keep] - design[keep] @ coefficients).std())
    curve_width = 1 + len(knot_ages)
    block = 1 + curve_width
    warmup_offset = len(compounds) * block
    traffic_offset = warmup_offset + len(WARMUP_AGES)
    wear = {
        name: coefficients[i * block + 1 : (i + 1) * block].copy()
        for i, name in enumerate(compounds)
    }
    intercepts = {name: float(coefficients[i * block]) for i, name in enumerate(compounds)}
    warmup = tuple(
        float(value) for value in coefficients[warmup_offset : warmup_offset + len(WARMUP_AGES)]
    )
    traffic = tuple(
        float(value)
        for value in coefficients[traffic_offset : traffic_offset + len(TRAFFIC_COLUMNS)]
    )
    model = WearModel(compounds, knot_ages, wear, intercepts, warmup, traffic, sigma, 0.0)
    return model, coefficients

"""Additive lap-time decomposition: race-level pace, fuel burn and wear curves.

A driver-race has one pace level; what the collection identifies is the shape
around it: linear fuel burn over race laps and a piecewise-linear wear curve
per compound over tyre age. The level is absorbed by centering every driver-race
group, so no track or driver dummy carries the level into predictions.
Uncertainty comes from race-level bootstrap replicates refitting the curves.
"""

from collections import Counter
from dataclasses import dataclass, replace

import numpy as np

KNOT_AGES = (4, 8, 12, 16, 20, 25, 30, 40)
MIN_COMPOUND_LAPS = 500
RHO_GRID = (0.0, 0.25, 0.5, 0.75, 1.0)


def wear_basis(age, knot_ages: tuple[int, ...] = KNOT_AGES) -> np.ndarray:
    """Piecewise-linear basis: a linear age term plus one hinge per knot.

    Scalar ages return a single row; sequences return one row per age.
    """
    ages = np.asarray(age, dtype=float)
    scalar = ages.ndim == 0
    ages = np.atleast_1d(ages)
    columns = [ages]
    columns.extend(np.maximum(ages - knot, 0.0) for knot in knot_ages)
    basis = np.column_stack(columns)
    return basis[0] if scalar else basis


def curve_value(wear_vector, age, knot_ages: tuple[int, ...] = KNOT_AGES) -> float:
    """Scalar piecewise-linear curve value at a single tyre age."""
    basis = np.atleast_2d(wear_basis(age, knot_ages)).ravel()
    return float(np.asarray(wear_vector) @ basis)


@dataclass(frozen=True)
class WearModel:
    compounds: tuple[str, ...]
    knot_ages: tuple[int, ...]
    wear: dict
    fuel: float
    sigma: float
    recency: float

    def curve(self, compound: str, age: float, race_lap: float, lap_reference: float) -> float:
        """Structured pace at one lap: wear curve plus fuel burn from the reference."""
        basis = wear_basis(age, self.knot_ages)
        wear_value = float(basis @ self.wear[compound])
        return wear_value + self.fuel * (race_lap - lap_reference)

    def with_recency(self, recency: float) -> "WearModel":
        return replace(self, recency=recency)


def modelled_compounds(rows, minimum_laps: int = MIN_COMPOUND_LAPS) -> tuple[str, ...]:
    counts = Counter(row["compound"] for row in rows)
    return tuple(sorted(name for name, count in counts.items() if count >= minimum_laps))


def _design(rows, compounds, knot_ages):
    width = len(compounds) * (1 + len(knot_ages)) + 1
    design = np.zeros((len(rows), width))
    seconds = np.empty(len(rows))
    groups: dict = {}
    offset = {name: index * (1 + len(knot_ages)) for index, name in enumerate(compounds)}
    for index, row in enumerate(rows):
        base = offset[row["compound"]]
        design[index, base : base + 1 + len(knot_ages)] = wear_basis(row["age"], knot_ages)
        design[index, -1] = row["race_lap"]
        seconds[index] = row["seconds"]
        groups.setdefault(row["group"], []).append(index)
    for members in groups.values():
        indices = np.array(members)
        design[indices] -= design[indices].mean(axis=0)
        seconds[indices] -= seconds[indices].mean()
    return design, seconds


def fit(rows, knot_ages: tuple[int, ...] = KNOT_AGES, minimum_laps: int = MIN_COMPOUND_LAPS):
    """Least-squares fit on centered rows; returns (model, coefficient vector)."""
    compounds = modelled_compounds(rows, minimum_laps)
    modelled = [row for row in rows if row["compound"] in compounds]
    design, seconds = _design(modelled, compounds, knot_ages)
    coefficients, _, _, _ = np.linalg.lstsq(design, seconds, rcond=None)
    residuals = seconds - design @ coefficients
    scale = 1.4826 * float(np.median(np.abs(residuals)))
    keep = np.abs(residuals) <= 4.0 * scale
    coefficients, _, _, _ = np.linalg.lstsq(design[keep], seconds[keep], rcond=None)
    sigma = float((seconds[keep] - design[keep] @ coefficients).std())
    block = 1 + len(knot_ages)
    wear = {
        name: coefficients[index * block : (index + 1) * block].copy()
        for index, name in enumerate(compounds)
    }
    model = WearModel(compounds, knot_ages, wear, float(coefficients[-1]), sigma, 0.0)
    return model, coefficients
import math

import pytest

from tyrecliff.models.wear import KNOT_AGES, fit, modelled_compounds, wear_basis


def _tagged(rows, name):
    return [{**row, "compound": name} for row in rows]


def _soft(age):
    return 0.02 * age + (0.04 * (age - 12) if age > 12 else 0.0)


def _medium(age):
    return 0.03 * age


def _warm(age):
    return 0.8 if age == 1 else (0.3 if age == 2 else 0.0)


def test_fit_recovers_wear_and_warmup_despite_common_fuel():
    """Staggered stints give each (race, lap) cell age and compound variation,
    so the curve and warm-up are identified while fuel burn-off stays a common
    effect removed by the two-way centering."""
    rows = []
    lengths = (14, 14, 14)
    compounds = ("SOFT", "MEDIUM", "SOFT")
    for race in range(4):
        for driver in range(8):
            start = driver % 4
            for stint, length in enumerate(lengths):
                wear = _soft if compounds[stint] == "SOFT" else _medium
                for age in range(1, length + 1):
                    lap = start + sum(lengths[:stint]) + age
                    rows.append(
                        {
                            "group": (race, lap),
                            "unit": (race, driver),
                            "compound": compounds[stint],
                            "age": age,
                            "seconds": (
                                90.0
                                + 0.3 * driver
                                + 0.2 * race
                                - 0.05 * lap
                                + wear(age)
                                + _warm(age)
                            ),
                        }
                    )
    model, _ = fit(rows, minimum_laps=1)
    assert model.compounds == ("MEDIUM", "SOFT")
    assert math.isclose(model.warmup[0], 0.8, abs_tol=0.005)
    assert math.isclose(model.warmup[1], 0.3, abs_tol=0.005)
    knot_index = KNOT_AGES.index(12)
    assert math.isclose(model.wear["SOFT"][0], 0.02, abs_tol=0.005)
    assert math.isclose(model.wear["SOFT"][1 + knot_index], 0.04, abs_tol=0.005)
    assert math.isclose(model.wear["MEDIUM"][0], 0.03, abs_tol=0.005)
    assert model.sigma < 1e-6


def test_basis_is_continuous_at_knots():
    coefficients = [1.0, 0.5, -0.2, 0.1, 0.0, 0.0, 0.0, 0.0, 0.0]
    knot = KNOT_AGES[2]
    below = wear_basis(knot - 1e-9).ravel() @ coefficients
    above = wear_basis(knot + 1e-9).ravel() @ coefficients
    assert math.isclose(below, above, abs_tol=1e-6)


def test_scarce_compounds_get_no_curve():
    soft = [
        {
            "group": f"cell-{group}",
            "unit": f"u{group}",
            "age": age,
            "seconds": 90.0 + 0.01 * age,
        }
        for group in range(30)
        for age in range(1, 21)
    ]
    wet = [
        {"group": "wet-cell", "unit": "wet", "age": age, "seconds": 90.0 + 0.02 * age}
        for age in range(1, 11)
    ]
    rows = _tagged(soft, "SOFT") + _tagged(wet, "WET")
    assert modelled_compounds(rows) == ("SOFT",)
    model, _ = fit(rows)
    assert "WET" not in model.wear
    assert "SOFT" in model.wear


def test_fuel_slope_recovers_common_progression():
    """The cell-effect regression recovers a known fuel slope exactly when
    driver levels are constant per driver-race; it never sees wear variation."""
    from tyrecliff.pipeline.wear import _fuel_slope

    laps = [
        {
            "race_id": race,
            "driver": driver,
            "number": lap,
            "seconds": 90.0 + 0.3 * int(driver) - 0.05 * lap,
            "exclusions": [],
        }
        for race in ("2023/1", "2023/2")
        for driver in ("1", "2", "3", "4")
        for lap in range(1, 21)
    ]
    assert _fuel_slope(laps, {"2023/1", "2023/2"}) == pytest.approx(-0.05)

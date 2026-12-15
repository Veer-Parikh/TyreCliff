import math

from tyrecliff.models.wear import KNOT_AGES, fit, modelled_compounds, wear_basis


def _tagged(rows, name):
    return [{**row, "compound": name} for row in rows]


def _soft(age):
    return 0.02 * age + (0.04 * (age - 12) if age > 12 else 0.0)


def _medium(age):
    return 0.03 * age


def test_fit_recovers_fuel_and_piecewise_wear():
    rows = []
    for name, wear in (("SOFT", _soft), ("MEDIUM", _medium)):
        for group in range(6):
            for stint in (1, 2):
                for age in range(1, 21):
                    race_lap = stint * 20 + age
                    rows.append(
                        {
                            "group": f"race{group}",
                            "compound": name,
                            "age": age,
                            "race_lap": race_lap,
                            "seconds": 90.0 + 0.05 * race_lap + wear(age),
                        }
                    )
    model, _ = fit(rows, minimum_laps=1)
    assert model.compounds == ("MEDIUM", "SOFT")
    assert math.isclose(model.fuel, 0.05, abs_tol=0.002)
    knot_index = KNOT_AGES.index(12)
    assert math.isclose(model.wear["SOFT"][0], 0.02, abs_tol=0.002)
    assert math.isclose(model.wear["SOFT"][1 + knot_index], 0.04, abs_tol=0.002)
    assert math.isclose(model.wear["MEDIUM"][0], 0.03, abs_tol=0.002)
    assert model.sigma < 1e-9


def test_basis_is_continuous_at_knots():
    coefficients = [1.0, 0.5, -0.2, 0.1, 0.0, 0.0, 0.0, 0.0, 0.0]
    knot = KNOT_AGES[2]
    below = wear_basis(knot - 1e-9).ravel() @ coefficients
    above = wear_basis(knot + 1e-9).ravel() @ coefficients
    assert math.isclose(below, above, abs_tol=1e-6)


def test_scarce_compounds_get_no_curve():
    rows = _tagged(
        [
            {
                "group": "race0",
                "age": age,
                "race_lap": age,
                "seconds": 90.0 + 0.01 * age,
            }
            for age in range(1, 11)
        ],
        "WET",
    ) + _tagged(
        [
            {
                "group": f"race{group}",
                "age": age,
                "race_lap": age,
                "seconds": 90.0 + 0.01 * age,
            }
            for group in range(30)
            for age in range(1, 21)
        ],
        "SOFT",
    )
    assert modelled_compounds(rows) == ("SOFT",)
    model, _ = fit(rows)
    assert "WET" not in model.wear
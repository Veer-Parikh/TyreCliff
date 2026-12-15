import json
from pathlib import Path

import pytest

from tyrecliff.pipeline.strategy import replay_case
from tyrecliff.strategy.simulator import FreshTyre, simulate


def test_pit_loss_and_tyre_reset_are_charged_once():
    result = simulate(
        cutoff_lap=7,
        race_laps=11,
        current_forecast=[95, 96],
        fresh_tyre=FreshTyre(85, 2),
        pit_loss_seconds=10,
    )
    assert result.stay_out.remaining_seconds == 95 + 3 * 96
    assert [plan.stop_lap for plan in result.stops] == [8, 9, 10]
    assert result.plan_for(8).remaining_seconds == 95 + 85 + 87 + 89 + 10
    assert result.plan_for(10).remaining_seconds == 95 + 96 + 96 + 85 + 10
    assert result.recommended.stop_lap == 8
    with pytest.raises(ValueError, match="outside"):
        result.plan_for(11)


def test_three_race_fixture_exercises_pit_stay_and_sensitivity():
    fixture = Path(__file__).resolve().parents[1] / "fixtures" / "pit_strategy.json"
    dataset = json.loads(fixture.read_text(encoding="utf-8"))
    recommended = [
        [replay.recommended.stop_lap for replay in replay_case(dataset, case).values()]
        for case in dataset["cases"]
    ]
    assert recommended == [[16, 16, 16], [None, None, None], [21, 21, None]]


def test_exact_pace_tie_favors_staying_out():
    result = simulate(
        cutoff_lap=7,
        race_laps=9,
        current_forecast=[90],
        fresh_tyre=FreshTyre(90, 0),
        pit_loss_seconds=0,
    )
    assert result.recommended == result.stay_out

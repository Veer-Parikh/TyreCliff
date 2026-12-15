import json
from pathlib import Path

import pytest

from tyrecliff.pipeline.strategy import replay_case


@pytest.mark.leakage
def test_replay_ignores_future_outcomes_and_rejects_future_history():
    path = Path(__file__).resolve().parents[1] / "fixtures" / "pit_strategy.json"
    dataset = json.loads(path.read_text(encoding="utf-8"))
    case = dataset["cases"][-1]
    result = replay_case(dataset, case)
    window = dataset["windows"][-1]
    window["target_seconds"] = [999.0, 888.0]
    case["actual_stop_lap"] = 21
    assert replay_case(dataset, case) == result

    window["history_laps"][-1] += 1
    with pytest.raises(ValueError, match="through the cutoff"):
        replay_case(dataset, case)

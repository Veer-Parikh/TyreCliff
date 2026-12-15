"""Frontend unit tests. Skipped without the frontend extra (streamlit, plotly)."""

import pytest

pytest.importorskip("streamlit")
pytest.importorskip("plotly")

from tyrecliff.frontend import charts, data  # noqa: E402
from tyrecliff.frontend.data import recorded_stop  # noqa: E402
from tyrecliff.frontend.pages import playground  # noqa: E402

SNAPSHOT = {
    "laps": [
        {
            "DriverNumber": "44",
            "LapNumber": "1",
            "LapTime": "0:01:30.000",
            "Stint": "1",
            "Compound": "SOFT",
            "TyreLife": "1",
            "PitInTime": "",
            "PitOutTime": "",
            "TrackStatus": "1",
            "Time": "0:01:00.000",
        },
        {
            "DriverNumber": "44",
            "LapNumber": "2",
            "LapTime": "0:01:31.000",
            "Stint": "1",
            "Compound": "SOFT",
            "TyreLife": "2",
            "PitInTime": "0:02:30.000",
            "PitOutTime": "",
            "TrackStatus": "1",
            "Time": "0:02:30.000",
        },
        {
            "DriverNumber": "44",
            "LapNumber": "3",
            "LapTime": "0:01:30.500",
            "Stint": "2",
            "Compound": "HARD",
            "TyreLife": "1",
            "PitInTime": "",
            "PitOutTime": "",
            "TrackStatus": "4",
            "Time": "0:04:00.000",
        },
    ],
    "weather": "Time,TrackTemp\n0:01:00.000,40.0\n0:04:00.000,41.5\n",
}

METRICS = {
    "metrics": [
        {
            "model": "last_value",
            "split": "test",
            "compound": "SOFT",
            "horizon": 1,
            "stint_laps": None,
            "n": 10,
            "mae_seconds": 0.5,
            "rmse_seconds": 1.0,
        },
        {
            "model": "last_value",
            "split": "test",
            "compound": "HARD",
            "horizon": 2,
            "stint_laps": None,
            "n": 10,
            "mae_seconds": 0.7,
            "rmse_seconds": 1.2,
        },
        {
            "model": "torch_gru",
            "split": "test",
            "compound": "SOFT",
            "horizon": 1,
            "stint_laps": None,
            "n": 5,
            "mae_seconds": 0.4,
            "rmse_seconds": 0.8,
        },
        {
            "model": "last_value",
            "split": "validation",
            "compound": "SOFT",
            "horizon": 1,
            "stint_laps": None,
            "n": 100,
            "mae_seconds": 9.9,
            "rmse_seconds": 9.9,
        },
    ]
}


def test_race_lap_frame_marks_eligibility():
    frame = charts.race_lap_frame(SNAPSHOT)
    assert len(frame) == 3
    assert frame.iloc[0]["seconds"] == 90.0
    assert not frame.iloc[0]["excluded"]
    assert frame.iloc[0]["track_temp"] == 40.0
    assert frame.iloc[1]["pit"] and frame.iloc[1]["excluded"]
    assert frame.iloc[2]["caution"] and not frame.iloc[2]["pit"]
    assert frame.iloc[2]["track_temp"] == 41.5


def test_model_accuracy_table_weights_by_n():
    table = charts.model_accuracy_table(METRICS, "test")
    assert table.iloc[0]["model"] == "torch_gru"
    last = table[table["model"] == "last_value"].iloc[0]
    assert last["windows"] == 20
    assert last["MAE (s)"] == pytest.approx(0.6)
    assert last["RMSE (s)"] == pytest.approx(((1.0**2 + 1.2**2) / 2) ** 0.5)


def test_cliff_table_aggregates_and_weights_onset():
    comparison = {
        "cliffs": [
            {
                "model": "last_value",
                "split": "test",
                "compound": "SOFT",
                "observed": 10,
                "negative": 100,
                "censored": 5,
                "matched": 1,
                "missed": 9,
                "false_alarm": 20,
                "onset_mae_laps": 0.2,
            },
            {
                "model": "last_value",
                "split": "test",
                "compound": "HARD",
                "observed": 10,
                "negative": 100,
                "censored": 5,
                "matched": 3,
                "missed": 7,
                "false_alarm": 30,
                "onset_mae_laps": 0.4,
            },
            {
                "model": "last_value",
                "split": "validation",
                "compound": "SOFT",
                "observed": 99,
                "negative": 0,
                "censored": 0,
                "matched": 0,
                "missed": 0,
                "false_alarm": 0,
                "onset_mae_laps": None,
            },
        ]
    }
    table = charts.cliff_table(comparison, "test")
    assert len(table) == 1
    row = table.iloc[0]
    assert row["observed"] == 20
    assert row["matched"] == 4
    assert row["false alarms"] == 50
    assert row["onset MAE (laps)"] == pytest.approx((0.2 * 1 + 0.4 * 3) / 4)


def test_ablation_table_takes_final_epoch():
    curves = [
        {"model": "torch_gru", "epoch": 1, "validation_rmse_seconds": 2.0},
        {"model": "torch_gru", "epoch": 2, "validation_rmse_seconds": 1.5},
    ]
    ablations = [
        {
            "model": "torch_gru",
            "variant": "fuel_proxy",
            "epoch": 1,
            "validation_rmse_seconds": 1.8,
        },
        {
            "model": "torch_gru",
            "variant": "fuel_proxy",
            "epoch": 2,
            "validation_rmse_seconds": 1.6,
        },
    ]
    table = charts.ablation_table(curves, ablations).set_index("variant")
    assert table.loc["base", "torch_gru"] == pytest.approx(1.5)
    assert table.loc["fuel_proxy", "torch_gru"] == pytest.approx(1.6)


def test_stint_bucket_table_splits_at_median():
    dataset = {
        "splits": {"2024/1": "test"},
        "laps": [
            {"race_id": "2024/1", "driver": "1", "stint": 1, "number": n} for n in range(1, 11)
        ]
        + [{"race_id": "2024/1", "driver": "1", "stint": 2, "number": n} for n in range(11, 31)],
    }
    comparison = {
        "metrics": [
            {
                "model": "last_value",
                "split": "test",
                "stint_laps": size,
                "mae_seconds": 0.5,
                "rmse_seconds": 1.0,
                "n": 10,
            }
            for size in (10, 20)
        ]
    }
    table = charts.stint_bucket_table(comparison, dataset, "test")
    assert table["median_stint"].iat[0] == 15
    buckets = table.set_index("bucket")
    assert buckets.loc["short", "windows"] == 10
    assert buckets.loc["long", "windows"] == 10


def test_recorded_stop_ignores_the_final_stint_end():
    dataset = {
        "laps": [
            {
                "race_id": "2025/1",
                "driver": "1",
                "stint": stint,
                "number": number,
                "seconds": 80.0,
                "exclusions": [],
            }
            for stint, span in ((1, range(1, 21)), (2, range(21, 46)), (3, range(46, 58)))
            for number in span
        ],
        "splits": {},
    }
    assert recorded_stop(dataset, "2025/1", "1", 10) == 20
    assert recorded_stop(dataset, "2025/1", "1", 30) == 45
    assert recorded_stop(dataset, "2025/1", "1", 50) is None


SIM_DATASET = {
    "settings": {"horizon": 3},
    "laps": [
        {
            "race_id": "2025/1",
            "driver": "1",
            "stint": (number - 1) // 20 + 1,
            "number": number,
            "seconds": 80.0,
            "exclusions": [],
        }
        for number in range(1, 41)
    ],
    "splits": {},
}
HISTORY = [80.0, 80.5, 81.0, 81.5, 82.0]


def test_fast_fresh_tyres_make_a_stop_win():
    replays = playground._simulate(
        SIM_DATASET, "2025/1", 20, HISTORY, 70.0, 0.03, [5.0], "last value"
    )
    assert replays[5.0].recommended.stop_lap is not None


def test_slow_fresh_tyres_keep_the_stay_out():
    replays = playground._simulate(
        SIM_DATASET, "2025/1", 20, HISTORY, 95.0, 0.03, [40.0], "last value"
    )
    assert replays[40.0].recommended.stop_lap is None


ARTIFACTS_READY = (
    data.DATA_DIR.joinpath("processed", "dataset.json").is_file()
    and data.ARTIFACTS.joinpath("comparison.json").is_file()
)


@pytest.mark.skipif(not ARTIFACTS_READY, reason="pipeline artifacts not present")
def test_app_renders_every_page():
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(
        str(data.ROOT / "src" / "tyrecliff" / "frontend" / "app.py"), default_timeout=300
    )
    app.run()
    assert not app.exception
    pages = ("Race explorer", "Results dashboard", "Strategy playground", "Prediction browser")
    for page in pages:
        app.sidebar.radio[0].set_value(page)
        app.run()
        assert not app.exception, f"{page} failed"

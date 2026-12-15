import pytest


@pytest.mark.leakage
def test_missing_weather_is_imputed_from_training_only():
    torch = pytest.importorskip("torch")
    from tyrecliff.features.sequence import ablation_channels

    training = torch.tensor([True, False, False])
    windows = [
        {"split": "train", "history_laps": [1, 2, 3], "history_track_temp_c": [None, 20, 30]},
        {
            "split": "validation",
            "history_laps": [8, 9, 10],
            "history_track_temp_c": [100, None, 110],
        },
        {"split": "test", "history_laps": [42, 43, 44]},
    ]
    channels, settings = ablation_channels(windows, training)
    assert settings["track_temperature"]["center"] == 25
    assert settings["fuel_proxy"]["center"] == -2
    assert channels["track_temperature"][0].tolist() == [[0, 1], [-1, 0], [1, 0]]
    assert channels["track_temperature"][2].tolist() == [[0, 1]] * 3
    del windows[0]["history_track_temp_c"]
    channels, settings = ablation_channels(windows, training)
    assert settings["track_temperature"]["status"] == "skipped"
    assert set(channels) == {"fuel_proxy"}

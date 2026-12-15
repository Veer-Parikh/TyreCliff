from statistics import mean


def last_value(history: list[float], horizon: int) -> float:
    return history[-1]


def linear_trend(history: list[float], horizon: int) -> float:
    center = (len(history) - 1) / 2
    average = mean(history)
    positions = [index - center for index in range(len(history))]
    slope = sum(
        position * (seconds - average) for position, seconds in zip(positions, history, strict=True)
    ) / sum(position**2 for position in positions)
    return average + slope * (center + horizon)


def lag_features(window: dict, compounds: list[str]) -> list[float]:
    history = window["history_residuals"]
    return [
        *history,
        history[-1] - history[0],
        window["tyre_age"],
        window["cutoff_lap"],
        *(float(window["compound"] == compound) for compound in compounds),
    ]


BOOST_SETTINGS = {
    "max_iter": 100,
    "max_leaf_nodes": 15,
    "learning_rate": 0.08,
    "early_stopping": False,
    "random_state": 42,
}


def make_boosting_model():
    from sklearn.ensemble import HistGradientBoostingRegressor

    return HistGradientBoostingRegressor(**BOOST_SETTINGS)

"""Build matched sequence covariates with training-only scaling."""

import math

import torch


def ablation_channels(windows: list[dict], training: torch.Tensor) -> tuple[dict, dict]:
    history = len(windows[0]["history_laps"])
    temperatures = []
    for window in windows:
        values = window.get("history_track_temp_c", [None] * history)
        if len(values) != history:
            raise ValueError("Track temperature history must match lap history")
        temperatures.append([float("nan") if value is None else value for value in values])
    weather = torch.tensor(temperatures, dtype=torch.float64)
    present = weather.isfinite()
    fuel = -torch.tensor([w["history_laps"] for w in windows], dtype=torch.float64)
    coverage = {}
    for split in ("train", "validation", "test"):
        mask = torch.tensor([w["split"] == split for w in windows], dtype=torch.bool)
        coverage[split] = {
            "observed_timesteps": present[mask].sum().item(),
            "total_timesteps": present[mask].numel(),
        }
    if any(coverage[split]["observed_timesteps"] == 0 for split in ("train", "validation")):
        weather_info = {
            "status": "skipped",
            "reason": "Track temperature needs observed training and validation samples",
            "coverage": coverage,
        }
    else:
        observed_training = weather[training][present[training]]
        center = observed_training.mean().item()
        scale = observed_training.std(correction=0).item() or 1.0
        normalized = ((weather - center) / scale).masked_fill(~present, 0)
        weather_info = {"status": "scored", "center": center, "scale": scale, "coverage": coverage}
    fuel_center = fuel[training].mean().item()
    fuel_scale = fuel[training].std(correction=0).item() or 1.0
    channels = {"fuel_proxy": ((fuel - fuel_center) / fuel_scale).unsqueeze(-1).float()}
    if weather_info["status"] == "scored":
        channels["track_temperature"] = torch.stack((normalized, ~present), dim=-1).float()
    if not all(math.isfinite(value) for value in (fuel_center, fuel_scale)) or any(
        not channel.isfinite().all() for channel in channels.values()
    ):
        raise ValueError("Nonfinite sequence covariate")
    return channels, {
        "track_temperature": weather_info,
        "fuel_proxy": {"status": "scored", "center": fuel_center, "scale": fuel_scale},
    }

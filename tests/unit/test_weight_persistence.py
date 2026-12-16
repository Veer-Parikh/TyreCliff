import numpy as np
import torch

from tyrecliff.models.recurrent import Recurrent, load_scratch, save_scratch
from tyrecliff.models.sequence import SequenceForecaster, load_bundle, save_bundle


def _trained_forecaster():
    torch.random.default_generator.manual_seed(0)
    model = SequenceForecaster("torch_gru", 3, 2, 4)
    optimizer = torch.optim.Adam(model.parameters(), lr=0.05)
    inputs = torch.randn(8, 3, 1)
    targets = torch.randn(8, 2)
    for _ in range(3):
        optimizer.zero_grad()
        (model(inputs) - targets).square().mean().backward()
        optimizer.step()
    return model


def test_sequence_bundle_round_trip_preserves_predictions(tmp_path):
    model = _trained_forecaster()
    path = tmp_path / "bundle.pt"
    save_bundle(path, {"torch_gru": model}, 3, 2, 4, 1)
    loaded = load_bundle(path)["torch_gru"]
    inputs = torch.randn(5, 3, 1)
    with torch.no_grad():
        assert torch.allclose(model(inputs), loaded(inputs), atol=1e-7)


def test_scratch_round_trip_preserves_outputs(tmp_path):
    model = Recurrent(1, 4, lstm=True, seed=0)
    head = np.random.default_rng(0).normal(size=(4, 2))
    bias = np.zeros(2)
    path = tmp_path / "scratch.npz"
    save_scratch(path, {"scratch_lstm": (model, head, bias)}, {"center": 1.0, "scale": 2.0})
    loaded, loaded_head, loaded_bias = load_scratch(path, "scratch_lstm", lstm=True, hidden_size=4)
    inputs = np.random.default_rng(1).normal(size=(2, 3, 1))
    expected = model.forward(inputs).output[:, -1] @ head + bias
    actual = loaded.forward(inputs).output[:, -1] @ loaded_head + loaded_bias
    assert np.allclose(expected, actual)
    with np.load(path) as data:
        assert float(data["center"]) == 1.0 and float(data["scale"]) == 2.0

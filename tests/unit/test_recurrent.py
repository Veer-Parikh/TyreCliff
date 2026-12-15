from dataclasses import fields

import pytest

np = pytest.importorskip("numpy")

from tyrecliff.models.recurrent import Recurrent, Weights  # noqa: E402


@pytest.fixture
def sequence():
    rng = np.random.default_rng(17)
    return (
        rng.normal(size=(2, 4, 3)),
        rng.normal(size=(2, 2)),
        rng.normal(size=(2, 2)),
        rng.normal(size=(2, 4, 2)),
        rng.normal(size=(2, 2)),
    )


@pytest.mark.parametrize("lstm", [False, True])
def test_bptt_matches_finite_differences(sequence, lstm):
    inputs, hidden, cell, output_grad, cell_grad = sequence
    if not lstm:
        cell = cell_grad = None
    model = Recurrent(3, 2, lstm=lstm, seed=42)

    def loss():
        trace = model.forward(inputs, hidden, cell)
        value = (trace.output * output_grad).sum()
        if lstm:
            value += (trace.cell[:, -1] * cell_grad).sum()
        return value

    grads = model.backward(model.forward(inputs, hidden, cell), output_grad, cell_grad)
    pairs = [(inputs, grads.inputs), (hidden, grads.initial_hidden)]
    pairs.extend(
        (getattr(model.weights, field.name), getattr(grads.weights, field.name))
        for field in fields(Weights)
    )
    if lstm:
        pairs.append((cell, grads.initial_cell))
    step = 1e-6
    for values, gradient in pairs:
        numeric = np.empty_like(values)
        for index in np.ndindex(values.shape):
            original = values[index]
            values[index] = original + step
            high = loss()
            values[index] = original - step
            low = loss()
            values[index] = original
            numeric[index] = (high - low) / (2 * step)
        np.testing.assert_allclose(gradient, numeric, rtol=1e-6, atol=1e-8)


def test_lstm_matches_pytorch(sequence):
    torch = pytest.importorskip("torch")
    inputs, hidden, cell, output_grad, cell_grad = sequence
    model = Recurrent(3, 2, lstm=True, seed=42)
    model.weights.bias_ih[:] = np.linspace(-0.4, 0.3, 8)
    model.weights.bias_hh[:] = np.linspace(0.1, 0.6, 8)
    reference = torch.nn.LSTM(3, 2, batch_first=True, dtype=torch.float64)
    with torch.no_grad():
        for field in fields(Weights):
            param = getattr(reference, f"{field.name}_l0")
            param.copy_(torch.from_numpy(getattr(model.weights, field.name)))

    x = torch.tensor(inputs, requires_grad=True)
    h0 = torch.tensor(hidden[None], requires_grad=True)
    c0 = torch.tensor(cell[None], requires_grad=True)
    output, (hn, cn) = reference(x, (h0, c0))
    (
        (output * torch.from_numpy(output_grad)).sum() + (cn * torch.from_numpy(cell_grad)).sum()
    ).backward()
    trace = model.forward(inputs, hidden, cell)
    grads = model.backward(trace, output_grad, cell_grad)

    def check(actual, expected):
        np.testing.assert_allclose(actual, expected.detach().numpy(), rtol=1e-10, atol=1e-12)

    check(trace.output, output)
    check(trace.hidden[:, -1], hn[0])
    check(trace.cell[:, -1], cn[0])
    check(grads.inputs, x.grad)
    check(grads.initial_hidden, h0.grad[0])
    check(grads.initial_cell, c0.grad[0])
    for field in fields(Weights):
        param = getattr(reference, f"{field.name}_l0")
        check(getattr(grads.weights, field.name), param.grad)

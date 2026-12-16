"""Single-layer, batch-first recurrent networks with explicit BPTT."""

from dataclasses import dataclass, fields

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.float64]


@dataclass
class Weights:
    weight_ih: Array
    weight_hh: Array
    bias_ih: Array
    bias_hh: Array


@dataclass
class Trace:
    inputs: Array
    hidden: Array
    cell: Array | None
    gates: Array | None

    @property
    def output(self) -> Array:
        return self.hidden[:, 1:]


@dataclass
class Gradients:
    weights: Weights
    inputs: Array
    initial_hidden: Array
    initial_cell: Array | None


class Recurrent:
    """Use 1 gate for tanh RNN or 4 gates for LSTM in i, f, g, o order."""

    def __init__(self, input_size: int, hidden_size: int, *, lstm: bool, seed: int):
        if min(input_size, hidden_size) < 1:
            raise ValueError("Input and hidden sizes must be positive")
        self.input_size = input_size
        self.hidden_size = hidden_size
        self.lstm = lstm
        rows = hidden_size * (4 if lstm else 1)
        rng = np.random.default_rng(seed)
        bound = hidden_size**-0.5
        self.weights = Weights(
            rng.uniform(-bound, bound, (rows, input_size)),
            rng.uniform(-bound, bound, (rows, hidden_size)),
            np.zeros(rows),
            np.zeros(rows),
        )

    def forward(
        self, inputs: Array, initial_hidden: Array | None = None, initial_cell: Array | None = None
    ) -> Trace:
        batch, steps, features = inputs.shape
        if features != self.input_size or min(batch, steps) < 1:
            raise ValueError("Expected a nonempty batch of sequences matching input_size")
        state_shape = (batch, self.hidden_size)
        if initial_hidden is not None and initial_hidden.shape != state_shape:
            raise ValueError("Initial hidden shape must match batch and hidden size")
        if initial_cell is not None and (not self.lstm or initial_cell.shape != state_shape):
            raise ValueError(
                "Initial cell state requires an LSTM and matching batch and hidden size"
            )
        hidden = np.zeros((batch, steps + 1, self.hidden_size))
        if initial_hidden is not None:
            hidden[:, 0] = initial_hidden
        cell = np.zeros_like(hidden) if self.lstm else None
        gates = np.empty((batch, steps, 4 * self.hidden_size)) if self.lstm else None
        if initial_cell is not None:
            cell[:, 0] = initial_cell

        weights = self.weights
        projected = inputs @ weights.weight_ih.T + weights.bias_ih + weights.bias_hh
        for step in range(steps):
            activation = projected[:, step] + hidden[:, step] @ weights.weight_hh.T
            if cell is None:
                hidden[:, step + 1] = np.tanh(activation)
                continue
            i, f, g, o = np.split(activation, 4, axis=1)
            i = np.exp(-np.logaddexp(0, -i))
            f = np.exp(-np.logaddexp(0, -f))
            g = np.tanh(g)
            o = np.exp(-np.logaddexp(0, -o))
            cell[:, step + 1] = f * cell[:, step] + i * g
            hidden[:, step + 1] = o * np.tanh(cell[:, step + 1])
            gates[:, step] = np.concatenate((i, f, g, o), axis=1)
        return Trace(inputs, hidden, cell, gates)

    def backward(
        self, trace: Trace, output_gradient: Array, final_cell_gradient: Array | None = None
    ) -> Gradients:
        """Backpropagate before updating weights. Include final hidden loss in the last output."""
        if output_gradient.shape != trace.output.shape:
            raise ValueError("Output gradient shape must match the hidden sequence")
        if final_cell_gradient is not None and (
            trace.cell is None or final_cell_gradient.shape != trace.hidden[:, 0].shape
        ):
            raise ValueError("Final cell gradient requires an LSTM and matching state shape")
        weights = self.weights
        input_grad = np.zeros(trace.inputs.shape)
        weight_ih = np.zeros_like(weights.weight_ih)
        weight_hh = np.zeros_like(weights.weight_hh)
        bias = np.zeros_like(weights.bias_ih)
        hidden_grad = np.zeros_like(trace.hidden[:, 0])
        cell_grad = final_cell_gradient
        if trace.cell is not None and cell_grad is None:
            cell_grad = np.zeros_like(hidden_grad)

        for step in reversed(range(trace.inputs.shape[1])):
            hidden_grad = hidden_grad + output_gradient[:, step]
            if trace.cell is None:
                activation_grad = hidden_grad * (1 - trace.hidden[:, step + 1] ** 2)
            else:
                i, f, g, o = np.split(trace.gates[:, step], 4, axis=1)
                tanh_cell = np.tanh(trace.cell[:, step + 1])
                cell_grad = cell_grad + hidden_grad * o * (1 - tanh_cell**2)
                activation_grad = np.concatenate(
                    (
                        cell_grad * g * i * (1 - i),
                        cell_grad * trace.cell[:, step] * f * (1 - f),
                        cell_grad * i * (1 - g**2),
                        hidden_grad * tanh_cell * o * (1 - o),
                    ),
                    axis=1,
                )
                cell_grad = cell_grad * f
            weight_ih += activation_grad.T @ trace.inputs[:, step]
            weight_hh += activation_grad.T @ trace.hidden[:, step]
            bias += activation_grad.sum(axis=0)
            input_grad[:, step] = activation_grad @ weights.weight_ih
            hidden_grad = activation_grad @ weights.weight_hh

        return Gradients(
            Weights(weight_ih, weight_hh, bias, bias.copy()), input_grad, hidden_grad, cell_grad
        )


def save_scratch(path, entries: dict, scalars: dict) -> None:
    """Persist trained scratch recurrent weights, heads and framing scalars."""
    arrays = {}
    for name, (model, head, bias) in entries.items():
        arrays[f"{name}.head"] = head
        arrays[f"{name}.bias"] = bias
        for field in fields(Weights):
            arrays[f"{name}.weight.{field.name}"] = getattr(model.weights, field.name)
    np.savez_compressed(
        path, **arrays, **{key: np.asarray(value) for key, value in scalars.items()}
    )


def load_scratch(path, name: str, *, lstm: bool, hidden_size: int, seed: int = 0):
    """Rebuild a trained scratch recurrent model with its head from a saved bundle."""
    data = np.load(path)
    model = Recurrent(1, hidden_size, lstm=lstm, seed=seed)
    for field in fields(Weights):
        getattr(model.weights, field.name)[...] = data[f"{name}.weight.{field.name}"]
    return model, data[f"{name}.head"], data[f"{name}.bias"]

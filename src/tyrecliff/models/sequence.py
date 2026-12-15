"""PyTorch forecasters with a common batch-first input and horizon readout."""

import torch
from torch import nn

MODELS = ("torch_gru", "torch_lstm", "temporal_transformer")


class SequenceForecaster(nn.Module):
    def __init__(self, model: str, history: int, horizon: int, width: int, input_size: int = 1):
        super().__init__()
        self.model = model
        if model == "torch_gru":
            self.encoder = nn.GRU(input_size, width, batch_first=True)
        elif model == "torch_lstm":
            self.encoder = nn.LSTM(input_size, width, batch_first=True)
        elif model == "temporal_transformer":
            self.project = nn.Linear(input_size, width)
            self.positions = nn.Parameter(torch.zeros(history, width))
            self.encoder = nn.TransformerEncoderLayer(
                width, nhead=2, dim_feedforward=2 * width, dropout=0, batch_first=True
            )
        else:
            raise ValueError(f"Unknown sequence model {model}")
        self.readout = nn.Linear(width, horizon)

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        if self.model == "temporal_transformer":
            sequence = self.encoder(self.project(inputs) + self.positions)
        else:
            sequence, _ = self.encoder(inputs)
        return self.readout(sequence[:, -1])

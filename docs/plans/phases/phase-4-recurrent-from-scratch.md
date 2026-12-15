# Phase 4 · Vanilla RNN and hand-written LSTM

- Roadmap: Week 12
- Status: Implemented and fixture-verified on 2026-12-14. Real training curves obtained on the 2023–2025 dataset (181,468 predictions).
- Depends on: [Phase 3](phase-3-baselines.md)

## Implementation

The NumPy implementations use a tanh RNN or an LSTM with manually differentiated gates. The LSTM uses PyTorch's input, forget, candidate, output gate order and separate input and recurrent biases. The parity test compares the hidden sequence, final hidden and cell states, and gradients with respect to both initial states, inputs, weights and biases in float64 (`rtol=1e-10`, `atol=1e-12`). Central finite differences check both networks with step `1e-6`, `rtol=1e-6`, and `atol=1e-8`.

With the prepared dataset available, run:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[recurrent,dev]"
.\.venv\Scripts\python.exe -m tyrecliff recurrent
```

The default artifact is `artifacts/recurrent.json`. It records seed, training settings, train-only normalization, per-epoch train and validation RMSE, and paired validation/test predictions for the baseline window keys. Both models use normalized lap-time residuals and one output per horizon. The training loss averages only observed targets. The default is 20 fixed epochs with seeded minibatch SGD. Use `--epochs`, `--dataset`, and `--output` to override the defaults. For the PyTorch parity test, install `.[parity,dev]` and run `python -m pytest tests/unit/test_recurrent.py`.

## Exit criteria

The parity and finite-difference tests pass. Run on the complete race dataset to save training curves and a reproducible configuration.

Update [current state](../../../memory/CURRENT_STATE.md) and link the verification evidence from the [audit index](../../audits/README.md).

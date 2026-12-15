# Development

From the repository root, use Python 3.11 or later.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m tyrecliff smoke
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pytest
```

On Linux/macOS, use `.venv/bin/python`. For Docker and CI parity, see the [first-run runbook](../runbooks/first-run.md).

Use module loggers and configure logging once at the CLI boundary. Logs include UTC timestamps, level, logger and message. When pipeline stages arrive, log run and race IDs, elapsed time, counts by exclusion reason, and failures with exception context. Send logs to stderr and capture them through the process runner.

Keep unit tests pure. Exercise CLI and later pipeline boundaries in integration tests with local fixtures. Put temporal checks under `tests/leakage/` and mark them `leakage`. Include canaries that deliberately pass overlapping folds or future observations and confirm the validator rejects them. CI runs entirely offline after image builds.

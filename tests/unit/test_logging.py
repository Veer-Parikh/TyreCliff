import json
import logging

from tyrecliff.core.logging import JsonFormatter


def test_format_produces_utc_json() -> None:
    record = logging.LogRecord("test", logging.INFO, __file__, 1, "rows=%s", (3,), None)
    payload = json.loads(JsonFormatter().format(record))
    assert payload["timestamp"].endswith("+00:00")
    assert payload["level"] == "INFO"
    assert payload["logger"] == "test"
    assert payload["message"] == "rows=3"


def test_format_preserves_exceptions() -> None:
    error = ValueError("invalid lap")
    record = logging.LogRecord(
        "test", logging.ERROR, __file__, 1, "failed", (), (ValueError, error, None)
    )
    assert "ValueError: invalid lap" in json.loads(JsonFormatter().format(record))["exception"]

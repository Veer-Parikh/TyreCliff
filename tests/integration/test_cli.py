import json
import subprocess
import sys


def test_smoke_command() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "tyrecliff", "smoke"], capture_output=True, text=True, check=True
    )
    assert json.loads(result.stderr)["message"] == "scaffold_ready"


def test_invalid_command_exits_with_usage_error() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "tyrecliff", "train"], capture_output=True, text=True, check=False
    )
    assert result.returncode == 2
    assert "invalid choice" in result.stderr

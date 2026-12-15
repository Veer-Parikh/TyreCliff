import json
import subprocess
import sys

import pytest


def test_plot_command_writes_two_pngs(tmp_path):
    pytest.importorskip("matplotlib")
    comparison = tmp_path / "comparison.json"
    comparison.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "curves": [{"model": "torch_gru", "epoch": 1, "validation_rmse_seconds": 1.5}],
                "ablation_curves": [
                    {
                        "model": "torch_gru",
                        "variant": "fuel_proxy",
                        "epoch": 1,
                        "validation_rmse_seconds": 1.4,
                    }
                ],
                "input_gradients": [
                    {
                        "model": "torch_gru",
                        "stint_laps": 20,
                        "n": 8,
                        "lap_offsets": [-2, -1, 0],
                        "mean_absolute_gradient": [0.01, 0.1, 0.4],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    output = tmp_path / "plots"
    subprocess.run(
        [
            sys.executable,
            "-m",
            "tyrecliff",
            "plot-comparison",
            "--comparison",
            str(comparison),
            "--output-dir",
            str(output),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=45,
    )
    files = sorted(output.iterdir())
    assert [path.name for path in files] == ["input-gradients.png", "validation-curves.png"]
    assert all(path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n") for path in files)

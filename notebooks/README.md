# Notebooks

Use notebooks for data inspection, gradient diagnostics and the three-race pit-strategy analysis. Keep reusable code under `src/tyrecliff/`.

[Pit strategy](pit-strategy.ipynb) runs three synthetic races from the checked-in fixture. Select the project's Python environment as the kernel, then run all cells. It works when opened from the repository root or the `notebooks` directory.

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[plots]"
.\.venv\Scripts\python.exe -m pip install ipykernel nbclient
```

The notebook shows how to switch to a prepared dataset and a historical case list after backfill. See the [phase plan](../docs/plans/phases/phase-6-pit-strategy.md) for the remaining real-data work.

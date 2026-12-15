# First run

Run commands from the repository root with Docker running in Linux container mode.

```powershell
docker compose --profile dev config --quiet
docker compose run --build --rm cli
docker compose --profile dev run --build --rm checks
```

The CLI should exit zero with `scaffold_ready` on stderr. The checks service runs Ruff lint and format checks followed by pytest. Builds pull the base image and install dependencies if they are uncached. Running services have no network or host data mounts in this phase.

If Docker cannot connect to the engine, run the [local checks](../guides/development.md) and record the Docker execution as unverified.

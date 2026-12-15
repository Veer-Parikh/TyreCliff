# ADR 0001 · Project foundation

- Date: 2026-12-09
- Status: Accepted for the scaffold

Use Python 3.11 with a single installable source-layout package. Reserve Docker for Linux batch jobs and checks, with a thin Compose entry point at the root and a Dockerfile under `infra/docker`. Add ML dependencies in the first phase that uses them. Use JSON logs on stderr and pytest plus Ruff for checks.

The runnable scaffold has no external data requirements. Python, Docker and shared documentation provide the same entry points across assistants. Version pinning for experiment reproducibility belongs in the experiment pipeline as dependency groups are introduced.

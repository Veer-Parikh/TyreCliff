# Infrastructure

The root Compose file references `docker/Dockerfile` using the repository root as build context. The runtime and checks targets both run as an unprivileged user. CI uses the same targets. The ingestion profile uses its own network-enabled target and mounts the project data directory. See the [collection runbook](../docs/runbooks/collect-races.md).

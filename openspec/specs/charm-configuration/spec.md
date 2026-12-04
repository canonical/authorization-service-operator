## Purpose

This capability governs how the charm validates and applies operator-supplied configuration. It ensures that all charm config options are properly validated before reaching the workload, provides meaningful `BlockedStatus` feedback when values are invalid, and maps config values to the workload's environment variables via the `EnvVarConvertible` protocol. It also covers resource requirements (`cpu`, `memory`) applied to the Kubernetes container via `KubernetesComputeResourcesPatch`.

## Requirements

### Requirement: log_level config is validated against accepted values
The charm SHALL validate `log_level` against `debug`, `info`, `warn`, `error`. Invalid values SHALL raise `ConfigError` and result in `BlockedStatus`.

#### Scenario: Valid log_level is accepted
- **WHEN** the operator sets `log_level` to `"debug"`
- **THEN** the charm accepts the value and includes `LOG_LEVEL=debug` in the Pebble layer environment

#### Scenario: Invalid log_level is rejected
- **WHEN** the operator sets `log_level` to an unlisted value (e.g., `"verbose"`)
- **THEN** `CharmConfig.from_charm()` raises `ConfigError`
- **AND** `_on_collect_status` reports `BlockedStatus` with a descriptive message

### Requirement: Default config values are applied when not overridden
The charm SHALL use defaults defined in `charmcraft.yaml` when the operator has not set a config option.

#### Scenario: No operator override
- **WHEN** `log_level` has not been set by the operator
- **THEN** the Pebble layer is built with `LOG_LEVEL=info` (from `charmcraft.yaml` default)

### Requirement: All charm config options are mapped to workload environment variables via EnvVarConvertible
`CharmConfig` SHALL implement `EnvVarConvertible` so `to_env_vars()` maps `log_level` (`LOG_LEVEL`), `dev` (`DEV`), `http_proxy` (`HTTP_PROXY`), `https_proxy` (`HTTPS_PROXY`), and `no_proxy` (`NO_PROXY`), excluding static `DEFAULT_CONTAINER_ENV` values.

#### Scenario: to_env_vars() includes all set config options
- **WHEN** `CharmConfig(log_level="debug", dev=True).to_env_vars()` is called
- **THEN** it returns a dict containing at least `{"LOG_LEVEL": "debug", "DEV": "true"}`

### Requirement: CPU and memory resource requirements are applied to the container
The charm SHALL apply optional `cpu` and `memory` config options to container `limits` and `requests` via `KubernetesComputeResourcesPatch` (`resource_reqs_func` in `__init__`) without injecting them as env vars, and set `BlockedStatus` on `patch_failed`.

#### Scenario: Resource requirements are applied when both cpu and memory are set
- **WHEN** the operator sets `cpu="500m"` and `memory="256Mi"`
- **THEN** `KubernetesComputeResourcesPatch` patches the StatefulSet with `limits={"cpu": "500m", "memory": "256Mi"}` and `requests={"cpu": "500m", "memory": "256Mi"}`

#### Scenario: Resource requirements are omitted when not set
- **WHEN** `cpu` and `memory` are unset
- **THEN** `KubernetesComputeResourcesPatch` is initialised with empty resource specs (no patching of cpu/memory)

#### Scenario: Resource patch failure sets BlockedStatus
- **WHEN** `KubernetesComputeResourcesPatch` emits `patch_failed`
- **THEN** `_on_collect_status` reports `BlockedStatus` with the event message

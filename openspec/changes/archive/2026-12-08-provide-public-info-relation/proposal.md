## Why

Downstream Identity Platform services (such as `tenant-service` and `hook-service`) need to discover the Authorization Service's HTTP (`service_url`) and gRPC (`grpc_url`) endpoints. Because the existing `authorization-service-info` relation carries sensitive PostgreSQL credentials intended exclusively for internal Authorization Service components, `authorization-service-operator` needs to provide a dedicated `authorization_service_public_info` interface package (`interfaces/authorization_service_public_info`) and expose the `authorization-service-public-info` relation (`interface: authorization_service_public_info`).

## What Changes

- Create a dedicated interface Python package under `interfaces/authorization_service_public_info` (`authorization-service-public-info`) providing `AuthorizationServicePublicInfoProvider`, `AuthorizationServicePublicInfoRequirer`, and `ProviderData`, modeled after `sso_service_info` and `tenant_service_info`.
- Declare `authorization-service-public-info` (`interface: authorization_service_public_info`) under `provides` in `charmcraft.yaml` and expose it in `terraform/main.tf`, `terraform/outputs.tf`, and `terraform/solution/outputs.tf`.
- Add `AUTHORIZATION_SERVICE_PUBLIC_INFO_INTEGRATION_NAME = "authorization-service-public-info"` in `src/constants.py` and import `HTTP_PORT` and `GRPC_PORT` from `authorization_service_operator_shared.constants` in `src/charm.py`.
- Instantiate `AuthorizationServicePublicInfoProvider` from `authorization_service_public_info` in `src/charm.py`, observe `self.authz_public_info_provider.on.ready`, and publish `service_url` and `grpc_url` from the leader unit during holistic reconciliation:
  - `grpc_url`: `f"{self.app.name}.{self.model.name}.svc.cluster.local:{GRPC_PORT}"`
  - `service_url`: `self.istio_ingress.external_url` if present, otherwise `f"http://{self.app.name}.{self.model.name}.svc.cluster.local:{HTTP_PORT}"`
- Add unit tests in `tests/unit/test_charm.py` and `tests/unit/test_public_info.py` verifying the interface library and public endpoint publication with and without Istio ingress.

### Workload Data Provenance

| Databag Field | Source / Value |
|---|---|
| `grpc_url` | `f"{self.app.name}.{self.model.name}.svc.cluster.local:{GRPC_PORT}"` |
| `service_url` | `self.istio_ingress.external_url` if present, else `f"http://{self.app.name}.{self.model.name}.svc.cluster.local:{HTTP_PORT}"` |

## Non-goals

- Modifying the existing internal `authorization-service-info` relation or sharing database/OpenFGA credentials over `authorization-service-public-info`.
- Adding new workload container environment variables.

## Capabilities

### New Capabilities
- `authorization-service-public-info-relation`: Dedicated interface library (`interfaces/authorization_service_public_info`) and Server charm provider for the `authorization-service-public-info` relation publishing `service_url` and `grpc_url` to downstream requirers.

### Modified Capabilities
<!-- None -->

## Impact

- **Interface package**: `interfaces/authorization_service_public_info/` (`pyproject.toml`, `README.md`, `src/authorization_service_public_info/__init__.py`).
- **Metadata, dependencies & Terraform**: `charmcraft.yaml`, `pyproject.toml`, `tox.ini`, `terraform/main.tf`, `terraform/outputs.tf`, `terraform/solution/outputs.tf`, `terraform/solution/MODULE_SPECS.md`.
- **Charm code**: `src/constants.py`, `src/charm.py`.
- **Tests**: `tests/unit/test_public_info.py`, `tests/unit/test_charm.py`.

## Context

`authorization-service-operator` (the Server charm) currently provides the `authorization-service-info` relation (`interface: authorization_service_info`) for internal components (`authorization-service-worker` and `authorization-service-listener`). That relation transmits sensitive PostgreSQL credentials (`db_secret_id`, `db_user`, etc.), migration version state, and OpenFGA store/model IDs.

External services in the Identity Platform (such as `tenant-service` and `hook-service`) need to discover the Authorization Service's HTTP and gRPC endpoints without receiving database credentials or pulling in the internal `authorization-service-operator-shared` library (which includes internal CLI, database, OpenFGA, and Kafka handlers). Following the pattern established by `sso-service-operator` (`interfaces/sso_service_info`), the `authorization-service-public-info` relation library lives in a dedicated standalone Python package at `interfaces/authorization_service_public_info` within `authorization-service-operator`.

## Goals / Non-Goals

**Goals:**
- Provide a self-contained interface package under `interfaces/authorization_service_public_info` (`authorization_service_public_info`) implementing `ProviderData`, `AuthorizationServicePublicInfoProvider`, and `AuthorizationServicePublicInfoRequirer`, modeled after `sso_service_info` and `tenant_service_info`.
- Declare `authorization-service-public-info` (`interface: authorization_service_public_info`) under `provides` in `charmcraft.yaml` and expose it in the Terraform module and solution (`terraform/main.tf`, `terraform/outputs.tf`, `terraform/solution/outputs.tf`).
- Instantiate `AuthorizationServicePublicInfoProvider` in `AuthorizationServiceCharm` (`src/charm.py`), observe `self.authz_public_info_provider.on.ready` via `_on_holistic_handler`, and publish `service_url` and `grpc_url` to all active `authorization-service-public-info` relation databags.
- Compute `grpc_url` as `f"{self.app.name}.{self.model.name}.svc.cluster.local:{GRPC_PORT}"` (`GRPC_PORT = 9091`) and `service_url` as `self.istio_ingress.external_url` when Istio ingress provides an external URL, falling back to `f"http://{self.app.name}.{self.model.name}.svc.cluster.local:{HTTP_PORT}"` (`HTTP_PORT = 8070`).

**Non-Goals:**
- Moving or modifying the existing `authorization-service-info` relation (which remains in `authorization-service-operator-shared` for a separate future PR).
- Adding new charm configuration options or container environment variables.

## Decisions

### 1. Dedicated Interface Package `interfaces/authorization_service_public_info`
- **Decision**: Create an installable Python package at `interfaces/authorization_service_public_info` (`name = "authorization-service-public-info"`, module `authorization_service_public_info`) with dependencies on `ops>=2.10.0` and `pydantic~=2.0`. In `authorization-service-operator`'s `pyproject.toml`, reference it as a local editable source (`{ path = "interfaces/authorization_service_public_info", editable = true }`). Downstream charms consume it via:
  ```
  authorization-service-public-info @ git+https://github.com/canonical/authorization-service-operator@<commit>#subdirectory=interfaces/authorization_service_public_info
  ```
- **Rationale**: Matches `canonical/sso-service-operator/tree/main/interfaces/sso_service_info`. Downstream charms (`tenant-service-operator`, `hook-service-operator`) only install the lightweight interface package rather than the entire `authorization-service-operator-shared` library.

### 2. Endpoint Resolution (`_service_url` and `_grpc_url`)
- **Decision**: Define properties on `AuthorizationServiceCharm` in `src/charm.py`:
  - `_grpc_url`: `f"{self.app.name}.{self.model.name}.svc.cluster.local:{GRPC_PORT}"` (bare `host:port`, matching `sso_service_info` and `tenant_service_info`).
  - `_service_url`: `self.istio_ingress.external_url or f"http://{self.app.name}.{self.model.name}.svc.cluster.local:{HTTP_PORT}"`, where `HTTP_PORT = 8070` and `GRPC_PORT = 9091` are imported from `authorization_service_operator_shared.constants`.
- **Rationale**: When an Istio ingress gateway is integrated and ready (`self.istio_ingress.external_url` returns `http(s)://<external_host>`), callers reach the HTTP service via the ingress URL; otherwise, in-cluster callers reach the Kubernetes service DNS on `HTTP_PORT` (`8070`). gRPC traffic uses the in-cluster service DNS on `GRPC_PORT` (`9091`) formatted as `host:port` as expected by standard gRPC client dialers.

### 3. Publishing Lifecycle in `_on_holistic_handler`
- **Decision**:
  - In `AuthorizationServicePublicInfoProvider`, observe `relation_created` to emit `self.on.ready` (matching `sso_service_info` and `tenant_service_info`).
  - In `AuthorizationServicePublicInfoRequirer`, return silently on `relation_changed` when the remote app databag is empty or invalid, emit `authorization_service_public_info_changed` when `self.is_ready()`, and emit `authorization_service_public_info_removed` on `relation_broken`.
  - Add a `_publish_public_info()` helper method on `AuthorizationServiceCharm` that calls:
    ```python
    self.authz_public_info_provider.update_relations_app_data(
        service_url=self._service_url,
        grpc_url=self._grpc_url,
    )
    ```
  - Invoke `self._publish_public_info()` in Phase 3 of `_on_holistic_handler` (after container connectivity, database readiness, schema migrations, OpenFGA model creation, and Pebble planning have succeeded), and observe `self.authz_public_info_provider.on.ready` -> `self._on_holistic_handler`.
- **Rationale**: Gating `_publish_public_info()` on Phase 3 ensures downstream requirers do not receive URLs before the Authorization Service workload is planned and ready to serve requests, while `_on_holistic_handler` (triggered by `on.ready` on `relation_created` as well as lifecycle/ingress/config events) keeps the relation databag up to date.

## Risks / Trade-offs

- **[Risk] Ingress URL becomes available or is removed after `authorization-service-public-info` is already joined** → Mitigation: `self.istio_ingress.requirer.on.ready` (emitted on both ingress `relation_changed` and `relation_broken`) triggers `_on_ingress_ready` -> `_on_holistic_handler`, which re-runs `_publish_public_info()` and updates `service_url` in the relation databag between the cluster-local fallback URL and `self.istio_ingress.external_url`.

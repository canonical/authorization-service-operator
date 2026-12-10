## 1. Interface Library Package

- [x] 1.1 Create `interfaces/authorization_service_public_info/pyproject.toml`, `interfaces/authorization_service_public_info/README.md`, and `interfaces/authorization_service_public_info/src/authorization_service_public_info/__init__.py` implementing `ProviderData`, `AuthorizationServicePublicInfoProvider`, `AuthorizationServicePublicInfoRequirer`, and events.
- [x] 1.2 Wire `authorization-service-public-info` into `pyproject.toml` (`dependencies`, `[tool.uv.sources]`, `[tool.ruff].include`) and `tox.ini` (`interfaces_path = {toxinidir}/interfaces/`).

## 2. Metadata, Terraform, and Constants

- [x] 2.1 In `charmcraft.yaml`, add `authorization-service-public-info` (`interface: authorization_service_public_info`, `optional: true`, with description) under `provides`.
- [x] 2.2 In `terraform/main.tf`, `terraform/outputs.tf`, `terraform/solution/outputs.tf`, and `terraform/solution/MODULE_SPECS.md`, add the `authorization-service-public-info` provides endpoint and Juju offer.
- [x] 2.3 In `src/constants.py`, add `AUTHORIZATION_SERVICE_PUBLIC_INFO_INTEGRATION_NAME = "authorization-service-public-info"`, and import `HTTP_PORT` and `GRPC_PORT` from `authorization_service_operator_shared.constants` in `src/charm.py`.

## 3. Charm Implementation

- [x] 3.1 In `src/charm.py`, instantiate `AuthorizationServicePublicInfoProvider` from `authorization_service_public_info` on `AUTHORIZATION_SERVICE_PUBLIC_INFO_INTEGRATION_NAME` and observe `self.authz_public_info_provider.on.ready` to trigger `self._on_holistic_handler`.
- [x] 3.2 In `src/charm.py`, add `_grpc_url` (`f"{self.app.name}.{self.model.name}.svc.cluster.local:{GRPC_PORT}"`), `_service_url` (`self.istio_ingress.external_url or f"http://{self.app.name}.{self.model.name}.svc.cluster.local:{HTTP_PORT}"`), and `_publish_public_info()` called in Phase 3 of `_on_holistic_handler` after workload prerequisites and Pebble planning succeed.

## 4. Unit Tests and Verification

- [x] 4.1 In `tests/unit/test_public_info.py` and `tests/unit/test_charm.py`, add unit tests covering `AuthorizationServicePublicInfoProvider` (`relation_created`) / `AuthorizationServicePublicInfoRequirer` and verifying that `authorization-service-public-info` publishes cluster-local `service_url` and `grpc_url` (`host:port`) when ready, publishes the Istio `external_url` as `service_url` when ingress is ready, updates/reverts `service_url` on ingress changes, does not publish when any workload prerequisite is unready, and does not write on non-leader units.
- [x] 4.2 Run `tox -e fmt`, `tox -e lint`, `tox -e unit`, and `openspec validate --all --strict` to verify all checks pass.

# Authorization Service Public Info Relation Specification

## Purpose
Governs the `authorization-service-public-info` relation interface package (`interfaces/authorization_service_public_info`) and its provider implementation in the Server charm for publishing public HTTP(S) and gRPC endpoints to external service requirers.

## Requirements

### Requirement: Authorization Service Public Info Interface Package
The repository SHALL provide a standalone Python package at `interfaces/authorization_service_public_info` (`authorization_service_public_info`) defining `ProviderData` (with non-empty stripped `service_url` and `grpc_url`), `AuthorizationServicePublicInfoProvider` (observing `relation_created` to emit `on.ready`), and `AuthorizationServicePublicInfoRequirer` for the `authorization-service-public-info` relation (`interface: authorization_service_public_info`).

#### Scenario: Provider emits ready event on relation_created
- **WHEN** `relation_created` fires on a charm using `AuthorizationServicePublicInfoProvider`
- **THEN** `AuthorizationServicePublicInfoProvider` SHALL emit `self.on.ready` (`AuthorizationServicePublicInfoReadyEvent`)

#### Scenario: Requirer reads valid service_url and grpc_url from databag
- **WHEN** an `authorization-service-public-info` relation exists and the provider application databag contains non-empty `service_url` and `grpc_url`
- **THEN** `AuthorizationServicePublicInfoRequirer.is_ready()` SHALL return `True`
- **AND** `get_provider_data()` SHALL return a `ProviderData` instance with matching `service_url` and `grpc_url`
- **AND** `get_service_url()` and `get_grpc_url()` SHALL return the respective URL strings
- **AND** `relation_changed` SHALL emit `authorization_service_public_info_changed`

#### Scenario: Requirer handles missing relation, empty databag, or incomplete databag
- **WHEN** no `authorization-service-public-info` relation exists, or `relation.app` is `None`, or either `service_url` or `grpc_url` is missing or empty/whitespace in the databag
- **THEN** `AuthorizationServicePublicInfoRequirer.is_ready()` SHALL return `False`
- **AND** `get_provider_data()`, `get_service_url()`, and `get_grpc_url()` SHALL return `None`
- **AND** `relation_changed` SHALL NOT emit `authorization_service_public_info_changed` or `authorization_service_public_info_removed`

#### Scenario: Requirer emits removed event when relation is broken
- **WHEN** `relation_broken` fires for the `authorization-service-public-info` relation
- **THEN** `AuthorizationServicePublicInfoRequirer` SHALL emit `authorization_service_public_info_removed`

### Requirement: Authorization Service Public Info Relation Provider in Server Charm
The Server charm SHALL declare an optional `authorization-service-public-info` provides endpoint (`interface: authorization_service_public_info`) in `charmcraft.yaml` and Terraform modules, and publish `service_url` and `grpc_url` via `AuthorizationServicePublicInfoProvider` once workload prerequisites and Pebble planning succeed. Published URLs are retained across transient prerequisite drops until updated or the relation is removed.

#### Scenario: Leader unit publishes cluster-local service_url and grpc_url when workload is ready and ingress is not configured
- **WHEN** an `authorization-service-public-info` relation is established on the leader unit, all workload prerequisites are satisfied, and no Istio ingress external URL is available
- **THEN** the Server charm SHALL publish `grpc_url` as `f"{self.app.name}.{self.model.name}.svc.cluster.local:{GRPC_PORT}"` (`GRPC_PORT = 9091`) and `service_url` as `f"http://{self.app.name}.{self.model.name}.svc.cluster.local:{HTTP_PORT}"` (`HTTP_PORT = 8070`) into the `authorization-service-public-info` application relation databag

#### Scenario: Leader unit publishes Istio external_url as service_url when workload and ingress are ready
- **WHEN** an `authorization-service-public-info` relation is established on the leader unit, all workload prerequisites are satisfied, and `self.istio_ingress.external_url` is present
- **THEN** the Server charm SHALL publish `service_url` as `self.istio_ingress.external_url` and `grpc_url` as `f"{self.app.name}.{self.model.name}.svc.cluster.local:{GRPC_PORT}"` into the `authorization-service-public-info` application relation databag

#### Scenario: Ingress readiness or removal refreshes published service_url
- **WHEN** an `authorization-service-public-info` relation is already published and the `ingress` relation subsequently becomes ready or is broken
- **THEN** `_on_holistic_handler` SHALL update `service_url` in the `authorization-service-public-info` application relation databag to `self.istio_ingress.external_url` when ingress is ready or revert it to `f"http://{self.app.name}.{self.model.name}.svc.cluster.local:{HTTP_PORT}"` when ingress is broken

#### Scenario: Public info is not published before workload prerequisites are ready
- **WHEN** `_on_holistic_handler` runs while the container is not connected or database/migration/OpenFGA prerequisites are not yet ready
- **THEN** the Server charm SHALL NOT write `service_url` or `grpc_url` to the `authorization-service-public-info` relation databag

#### Scenario: Provider ready event triggers holistic reconciliation
- **WHEN** a requirer charm creates the `authorization-service-public-info` relation
- **THEN** `AuthorizationServicePublicInfoProvider` emits `on.ready`, triggering `_on_holistic_handler` on the Server charm to evaluate readiness and publish `service_url` and `grpc_url`

#### Scenario: Non-leader unit does not write to relation databag
- **WHEN** `_on_holistic_handler` runs on a non-leader unit with an active `authorization-service-public-info` relation
- **THEN** the unit SHALL NOT write to the `authorization-service-public-info` application relation databag

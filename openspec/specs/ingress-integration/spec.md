## Purpose

This capability governs how the Authorization Service REST API is exposed externally. It covers the ingress route configuration submitted to `istio-ingress-k8s` via the `charmlibs.interfaces.istio_ingress_route` interface, and the downstream `forward-auth` integration that enables Istio to delegate authorization decisions to the Authorization Service.

## Requirements

### Requirement: Charm provides an ingress relation to expose the service
The charm SHALL declare a `requires` ingress relation via `charmlibs.interfaces.istio_ingress_route` (`IstioIngressIntegration` in `src/integrations.py`) and observe `istio_ingress.requirer.on.ready` to call `submit_routes()`.

#### Scenario: Ingress relation is established
- **WHEN** the ingress relation is joined and the provider publishes `external_host`
- **THEN** the charm calls `submit_routes()` to publish route config
- **AND** reads the external URL and logs it

#### Scenario: Ingress relation is not established
- **WHEN** no ingress relation is present
- **THEN** the charm continues to operate normally
- **AND** the unit status is NOT set to `BlockedStatus` solely due to missing ingress

### Requirement: Ingress submits HTTP routes for the REST API
The charm SHALL submit an `IstioIngressRouteConfig` with a single HTTP `Listener` (`INGRESS_HTTPS_PORT` 443 when TLS is enabled, else `INGRESS_HTTP_PORT` 80) and an `HTTPRoute` matching `/v1` to `BackendRef(service=self.app_name, port=HTTP_PORT)`.

#### Scenario: HTTP route is submitted for REST API
- **WHEN** `submit_routes()` is called on `IstioIngressIntegration`
- **THEN** an `HTTPRoute` matching `/v1` is submitted for port `HTTP_PORT`

### Requirement: Charm provides forward-auth for Istio mesh authorization
The charm SHALL declare an optional `provides` `forward-auth` relation (`ForwardAuthProvider`) instantiated at `__init__` with `decisions_address=f"grpc://{self.app.name}.{self.model.name}.svc.cluster.local:{GRPC_PORT}"` and `app_names=[self.app.name]`. Its absence SHALL NOT cause `BlockedStatus`.

#### Scenario: forward-auth relation created → config is published
- **WHEN** the `forward-auth` relation is created
- **THEN** `ForwardAuthProvider` publishes the config to the relation databag
- **AND** `decisions_address` is `grpc://<app>.<model>.svc.cluster.local:9091`
- **AND** `app_names` contains the application name

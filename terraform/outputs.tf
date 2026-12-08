# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

output "application" {
  description = "The deployed juju_application resource"
  value       = juju_application.authorization_service
}

output "provides" {
  description = "Map of provides endpoint names"
  value = {
    authorization-service-info        = "authorization-service-info"
    authorization-service-public-info = "authorization-service-public-info"
    forward-auth                      = "forward-auth"
    grafana-dashboard                 = "grafana-dashboard"
    metrics-endpoint                  = "metrics-endpoint"
  }
}

output "requires" {
  description = "Map of requires endpoint names"
  value = {
    ingress     = "ingress"
    logging     = "logging"
    openfga     = "openfga"
    pg-database = "pg-database"
    sts-info    = "sts-info"
    tracing     = "tracing"
  }
}

output "offers" {
  description = "The Juju offers that the charm provides"
  value = {
    authorization-service-info        = juju_offer.authorization_service_info
    authorization-service-public-info = juju_offer.authorization_service_public_info
    forward-auth                      = juju_offer.forward_auth
  }
}

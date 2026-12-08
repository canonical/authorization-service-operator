# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

"""Interface library for sharing authorization-service's public endpoints with other charms.

Downstream services (such as tenant-service and hook-service) call authorization-service
over HTTP or gRPC; this relation tells them where without exposing sensitive internal
database credentials from authorization-service-info.

## Getting Started

The library is a Python package in authorization-service-operator's repository. Add it to the
charm's dependencies at a commit of that repository:

```
authorization-service-public-info @ git+https://github.com/canonical/authorization-service-operator@<commit>#subdirectory=interfaces/authorization_service_public_info
```

and add `git` to the `build-packages` of the charm's part in `charmcraft.yaml`.

Provider side (authorization-service):

```yaml
provides:
  authorization-service-public-info:
    interface: authorization_service_public_info
```

```python
from authorization_service_public_info import AuthorizationServicePublicInfoProvider

class AuthorizationServiceCharm(CharmBase):
    def __init__(self, *args):
        self.authz_public_info = AuthorizationServicePublicInfoProvider(self)
        self.framework.observe(self.authz_public_info.on.ready, self._on_ready)

    def _on_ready(self, event):
        self.authz_public_info.update_relations_app_data(
            service_url="http://authorization-service.model.svc.cluster.local:8070",
            grpc_url="authorization-service.model.svc.cluster.local:9091",
        )
```

Requirer side (e.g. tenant-service; `limit: 1` is required):

```yaml
requires:
  authorization-service-public-info:
    interface: authorization_service_public_info
    limit: 1
    optional: true
```

```python
from authorization_service_public_info import AuthorizationServicePublicInfoRequirer

class TenantServiceCharm(CharmBase):
    def __init__(self, *args):
        self.authz_public_info = AuthorizationServicePublicInfoRequirer(self)
        self.framework.observe(
            self.authz_public_info.on.authorization_service_public_info_changed,
            self._on_changed,
        )

    def _on_changed(self, event):
        grpc_url = self.authz_public_info.get_grpc_url()
        service_url = self.authz_public_info.get_service_url()
```
"""

import logging
from typing import Optional

from ops.charm import CharmBase, RelationBrokenEvent, RelationChangedEvent, RelationCreatedEvent
from ops.framework import EventBase, EventSource, Object, ObjectEvents
from pydantic import BaseModel, ConfigDict, Field, ValidationError

RELATION_NAME = "authorization-service-public-info"
INTERFACE_NAME = "authorization_service_public_info"

logger = logging.getLogger(__name__)


class ProviderData(BaseModel):
    """Data published by authorization-service into the relation databag."""

    model_config = ConfigDict(str_strip_whitespace=True)

    service_url: str = Field(min_length=1)
    grpc_url: str = Field(min_length=1)


class AuthorizationServicePublicInfoReadyEvent(EventBase):
    """Event emitted when the relation is created (provider) or has valid data (requirer)."""


class AuthorizationServicePublicInfoRemovedEvent(EventBase):
    """Event emitted when the relation is removed or data is no longer available."""


class AuthorizationServicePublicInfoProviderEvents(ObjectEvents):
    """Events for AuthorizationServicePublicInfoProvider."""

    ready = EventSource(AuthorizationServicePublicInfoReadyEvent)


class AuthorizationServicePublicInfoRequirerEvents(ObjectEvents):
    """Events for AuthorizationServicePublicInfoRequirer."""

    authorization_service_public_info_changed = EventSource(
        AuthorizationServicePublicInfoReadyEvent
    )
    authorization_service_public_info_removed = EventSource(
        AuthorizationServicePublicInfoRemovedEvent
    )


class AuthorizationServicePublicInfoProvider(Object):
    """Provider side of the authorization-service-public-info relation."""

    on = AuthorizationServicePublicInfoProviderEvents()

    def __init__(self, charm: CharmBase, relation_name: str = RELATION_NAME) -> None:
        super().__init__(charm, relation_name)
        self._charm = charm
        self._relation_name = relation_name

        self.framework.observe(
            self._charm.on[relation_name].relation_created,
            self._on_relation_created,
        )

    def _on_relation_created(self, event: RelationCreatedEvent) -> None:
        self.on.ready.emit()

    def update_relations_app_data(self, service_url: str, grpc_url: str) -> None:
        """Write service_url and grpc_url into all active relation databags."""
        if not self._charm.unit.is_leader():
            return

        data = ProviderData(service_url=service_url, grpc_url=grpc_url)
        for relation in self._charm.model.relations.get(self._relation_name, []):
            relation.data[self._charm.app].update(data.model_dump())


class AuthorizationServicePublicInfoRequirer(Object):
    """Requirer side of the authorization-service-public-info relation."""

    on = AuthorizationServicePublicInfoRequirerEvents()

    def __init__(self, charm: CharmBase, relation_name: str = RELATION_NAME) -> None:
        super().__init__(charm, relation_name)
        self._charm = charm
        self._relation_name = relation_name

        self.framework.observe(
            self._charm.on[relation_name].relation_changed,
            self._on_relation_changed,
        )
        self.framework.observe(
            self._charm.on[relation_name].relation_broken,
            self._on_relation_broken,
        )

    def _on_relation_changed(self, event: RelationChangedEvent) -> None:
        if not event.relation.app or not event.relation.data.get(event.relation.app):
            return
        if self.is_ready():
            self.on.authorization_service_public_info_changed.emit()

    def _on_relation_broken(self, event: RelationBrokenEvent) -> None:
        self.on.authorization_service_public_info_removed.emit()

    def is_ready(self) -> bool:
        """Return True if the relation exists and contains valid data."""
        return self.get_provider_data() is not None

    def get_provider_data(self) -> Optional[ProviderData]:
        """Return parsed ProviderData, or None if unavailable or invalid."""
        relation = self._charm.model.get_relation(self._relation_name)
        if not relation or not relation.app:
            return None
        raw = dict(relation.data[relation.app])
        if not raw:
            return None
        try:
            return ProviderData(**raw)
        except ValidationError as exc:
            logger.warning(
                "Invalid data in authorization-service-public-info relation databag: %s",
                exc.errors(),
            )
            return None

    def get_service_url(self) -> Optional[str]:
        """Return authorization-service's HTTP URL, or None if unavailable."""
        data = self.get_provider_data()
        return data.service_url if data else None

    def get_grpc_url(self) -> Optional[str]:
        """Return authorization-service's gRPC URL, or None if unavailable."""
        data = self.get_provider_data()
        return data.grpc_url if data else None

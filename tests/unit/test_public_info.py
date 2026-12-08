# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

"""Unit tests for the authorization_service_public_info interface package."""

import ops
import pytest
from authorization_service_public_info import (
    INTERFACE_NAME,
    RELATION_NAME,
    AuthorizationServicePublicInfoProvider,
    AuthorizationServicePublicInfoReadyEvent,
    AuthorizationServicePublicInfoRemovedEvent,
    AuthorizationServicePublicInfoRequirer,
    ProviderData,
)
from ops import testing
from pydantic import ValidationError

PROVIDER_META = {
    "name": "provider-charm",
    "provides": {
        RELATION_NAME: {"interface": INTERFACE_NAME},
    },
}

REQUIRER_META = {
    "name": "requirer-charm",
    "requires": {
        RELATION_NAME: {"interface": INTERFACE_NAME, "limit": 1},
    },
}


class DummyProviderCharm(ops.CharmBase):
    """Minimal provider charm for testing AuthorizationServicePublicInfoProvider."""

    def __init__(self, framework: ops.Framework) -> None:
        super().__init__(framework)
        self.provider = AuthorizationServicePublicInfoProvider(self)
        self.framework.observe(self.provider.on.ready, self._on_ready)

    def _on_ready(self, event: AuthorizationServicePublicInfoReadyEvent) -> None:
        self.provider.update_relations_app_data(
            service_url="http://authorization-service:8070",
            grpc_url="authorization-service:9091",
        )


class DummyRequirerCharm(ops.CharmBase):
    """Minimal requirer charm for testing AuthorizationServicePublicInfoRequirer."""

    def __init__(self, framework: ops.Framework) -> None:
        super().__init__(framework)
        self.requirer = AuthorizationServicePublicInfoRequirer(self)
        self.framework.observe(
            self.requirer.on.authorization_service_public_info_changed,
            self._on_changed,
        )
        self.framework.observe(
            self.requirer.on.authorization_service_public_info_removed,
            self._on_removed,
        )

    def _on_changed(self, event: AuthorizationServicePublicInfoReadyEvent) -> None:
        pass

    def _on_removed(self, event: AuthorizationServicePublicInfoRemovedEvent) -> None:
        pass


def test_public_info_constants() -> None:
    """Test module constants."""
    assert RELATION_NAME == "authorization-service-public-info"
    assert INTERFACE_NAME == "authorization_service_public_info"


@pytest.mark.parametrize(
    "service_url, grpc_url",
    [
        ("", "authorization-service:9091"),
        ("   ", "authorization-service:9091"),
        ("http://authorization-service:8070", ""),
        ("http://authorization-service:8070", "   "),
    ],
)
def test_provider_data_rejects_empty_or_whitespace_urls(service_url: str, grpc_url: str) -> None:
    """Test ProviderData rejects empty or whitespace-only URLs."""
    with pytest.raises(ValidationError):
        ProviderData(service_url=service_url, grpc_url=grpc_url)


def test_provider_data_strips_whitespace_and_ignores_extra_keys() -> None:
    """Test ProviderData strips surrounding whitespace and tolerates extra keys."""
    data = ProviderData(**{
        "service_url": "  http://authorization-service:8070  ",
        "grpc_url": "  authorization-service:9091  ",
        "extra_field": "ignored",
    })
    assert data.service_url == "http://authorization-service:8070"
    assert data.grpc_url == "authorization-service:9091"


def test_provider_relation_created_emits_ready_and_writes_databag_when_leader() -> None:
    """Test provider emits ready on relation_created and writes databags across multiple requirers."""
    ctx = testing.Context(DummyProviderCharm, meta=PROVIDER_META)
    rel_1 = testing.Relation(
        endpoint=RELATION_NAME,
        interface=INTERFACE_NAME,
        remote_app_name="tenant-service",
    )
    rel_2 = testing.Relation(
        endpoint=RELATION_NAME,
        interface=INTERFACE_NAME,
        remote_app_name="hook-service",
    )
    state = testing.State(leader=True, relations=[rel_1, rel_2])

    out = ctx.run(ctx.on.relation_created(rel_1), state)

    assert any(isinstance(e, AuthorizationServicePublicInfoReadyEvent) for e in ctx.emitted_events)
    expected = {
        "service_url": "http://authorization-service:8070",
        "grpc_url": "authorization-service:9091",
    }
    assert out.get_relation(rel_1.id).local_app_data == expected
    assert out.get_relation(rel_2.id).local_app_data == expected


def test_provider_update_relations_app_data_overwrites_existing_urls() -> None:
    """Test provider overwrites existing databag values when URLs change."""
    ctx = testing.Context(DummyProviderCharm, meta=PROVIDER_META)
    rel = testing.Relation(
        endpoint=RELATION_NAME,
        interface=INTERFACE_NAME,
        remote_app_name="tenant-service",
        local_app_data={
            "service_url": "http://authorization-service:8070",
            "grpc_url": "authorization-service:9091",
        },
    )
    state = testing.State(leader=True, relations=[rel])

    with ctx(ctx.on.update_status(), state) as manager:
        manager.charm.provider.update_relations_app_data(
            service_url="https://authz.example.com",
            grpc_url="authorization-service:9091",
        )
        out = manager.run()

    assert out.get_relation(rel.id).local_app_data == {
        "service_url": "https://authz.example.com",
        "grpc_url": "authorization-service:9091",
    }


def test_provider_non_leader_does_not_write_databag() -> None:
    """Test provider emits ready on relation_created but does not write databag when not leader."""
    ctx = testing.Context(DummyProviderCharm, meta=PROVIDER_META)
    rel = testing.Relation(
        endpoint=RELATION_NAME,
        interface=INTERFACE_NAME,
        remote_app_name="tenant-service",
    )
    state = testing.State(leader=False, relations=[rel])

    out = ctx.run(ctx.on.relation_created(rel), state)

    assert any(isinstance(e, AuthorizationServicePublicInfoReadyEvent) for e in ctx.emitted_events)
    assert out.get_relation(rel.id).local_app_data == {}


def test_requirer_when_no_relation() -> None:
    """Test requirer returns False/None when no relation exists."""
    ctx = testing.Context(DummyRequirerCharm, meta=REQUIRER_META)
    with ctx(ctx.on.update_status(), testing.State()) as manager:
        requirer = manager.charm.requirer
        assert requirer.is_ready() is False
        assert requirer.get_provider_data() is None
        assert requirer.get_service_url() is None
        assert requirer.get_grpc_url() is None


def test_requirer_valid_data_emits_changed_and_returns_urls() -> None:
    """Test requirer emits changed event, strips whitespace, ignores extra keys, and returns URLs."""
    ctx = testing.Context(DummyRequirerCharm, meta=REQUIRER_META)
    rel = testing.Relation(
        endpoint=RELATION_NAME,
        interface=INTERFACE_NAME,
        remote_app_name="authorization-service",
        remote_app_data={
            "service_url": "  http://authorization-service:8070  ",
            "grpc_url": "  authorization-service:9091  ",
            "future_key": "ignored",
        },
    )
    state = testing.State(relations=[rel])

    with ctx(ctx.on.relation_changed(rel), state) as manager:
        requirer = manager.charm.requirer
        assert requirer.is_ready() is True
        data = requirer.get_provider_data()
        assert data is not None
        assert data.service_url == "http://authorization-service:8070"
        assert data.grpc_url == "authorization-service:9091"
        assert requirer.get_service_url() == "http://authorization-service:8070"
        assert requirer.get_grpc_url() == "authorization-service:9091"
        manager.run()

    assert any(isinstance(e, AuthorizationServicePublicInfoReadyEvent) for e in ctx.emitted_events)
    assert not any(
        isinstance(e, AuthorizationServicePublicInfoRemovedEvent) for e in ctx.emitted_events
    )


@pytest.mark.parametrize(
    "remote_app_data",
    [
        {"service_url": "http://authorization-service:8070"},
        {"service_url": "   ", "grpc_url": "authorization-service:9091"},
        {"service_url": "http://authorization-service:8070", "grpc_url": "   "},
    ],
)
def test_requirer_incomplete_or_whitespace_data_does_not_emit_changed(
    remote_app_data: dict[str, str],
) -> None:
    """Test requirer does not emit changed event when remote app data is incomplete or whitespace."""
    ctx = testing.Context(DummyRequirerCharm, meta=REQUIRER_META)
    rel = testing.Relation(
        endpoint=RELATION_NAME,
        interface=INTERFACE_NAME,
        remote_app_name="authorization-service",
        remote_app_data=remote_app_data,
    )
    state = testing.State(relations=[rel])

    with ctx(ctx.on.relation_changed(rel), state) as manager:
        requirer = manager.charm.requirer
        assert requirer.is_ready() is False
        assert requirer.get_provider_data() is None
        assert requirer.get_service_url() is None
        assert requirer.get_grpc_url() is None
        manager.run()

    assert not any(
        isinstance(e, AuthorizationServicePublicInfoReadyEvent) for e in ctx.emitted_events
    )
    assert not any(
        isinstance(e, AuthorizationServicePublicInfoRemovedEvent) for e in ctx.emitted_events
    )


def test_requirer_empty_app_data_does_not_emit_events() -> None:
    """Test requirer returns silently when remote app databag is empty on relation_changed."""
    ctx = testing.Context(DummyRequirerCharm, meta=REQUIRER_META)
    rel = testing.Relation(
        endpoint=RELATION_NAME,
        interface=INTERFACE_NAME,
        remote_app_name="authorization-service",
        remote_app_data={},
    )
    state = testing.State(relations=[rel])

    with ctx(ctx.on.relation_changed(rel), state) as manager:
        requirer = manager.charm.requirer
        assert requirer.is_ready() is False
        assert requirer.get_provider_data() is None
        assert requirer.get_service_url() is None
        assert requirer.get_grpc_url() is None
        manager.run()

    assert not any(
        isinstance(e, AuthorizationServicePublicInfoRemovedEvent) for e in ctx.emitted_events
    )
    assert not any(
        isinstance(e, AuthorizationServicePublicInfoReadyEvent) for e in ctx.emitted_events
    )


def test_requirer_relation_broken_emits_removed_and_getters_return_none() -> None:
    """Test requirer emits removed event and getters return None when relation_broken fires."""
    ctx = testing.Context(DummyRequirerCharm, meta=REQUIRER_META)
    rel = testing.Relation(
        endpoint=RELATION_NAME,
        interface=INTERFACE_NAME,
        remote_app_name="authorization-service",
        remote_app_data={
            "service_url": "http://authorization-service:8070",
            "grpc_url": "authorization-service:9091",
        },
    )
    state = testing.State(relations=[rel])

    with ctx(ctx.on.relation_broken(rel), state) as manager:
        manager.run()
        requirer = manager.charm.requirer
        assert requirer.is_ready() is False
        assert requirer.get_provider_data() is None
        assert requirer.get_service_url() is None
        assert requirer.get_grpc_url() is None

    assert any(
        isinstance(e, AuthorizationServicePublicInfoRemovedEvent) for e in ctx.emitted_events
    )

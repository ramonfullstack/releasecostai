"""Integration application service: selects the active repository adapter."""

from app.modules.integrations.repository import (
    Integration,
    IntegrationRepository,
    build_integration_repository,
)

__all__ = ["Integration", "IntegrationRepository", "integration_store"]

integration_store: IntegrationRepository = build_integration_repository()

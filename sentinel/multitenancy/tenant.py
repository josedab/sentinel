"""Tenant management for multi-tenant SaaS.

This module provides tenant management capabilities
including creation, configuration, and isolation.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any
from uuid import uuid4

logger = logging.getLogger(__name__)


class TenantStatus(str, Enum):
    """Status of a tenant."""

    ACTIVE = "active"
    SUSPENDED = "suspended"
    TRIAL = "trial"
    PENDING = "pending"
    DELETED = "deleted"


class TenantTier(str, Enum):
    """Subscription tier."""

    FREE = "free"
    STARTER = "starter"
    PROFESSIONAL = "professional"
    ENTERPRISE = "enterprise"


@dataclass
class TenantSettings:
    """Tenant-specific settings.

    Attributes:
        max_models: Maximum number of models.
        max_predictions_per_day: Daily prediction limit.
        retention_days: Data retention period.
        features_enabled: Enabled features.
    """

    max_models: int = 5
    max_predictions_per_day: int = 10000
    max_api_calls_per_hour: int = 1000
    retention_days: int = 30
    features_enabled: list[str] = field(default_factory=lambda: ["drift_detection", "alerts"])
    custom_settings: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def for_tier(cls, tier: TenantTier) -> "TenantSettings":
        """Get default settings for a tier.

        Args:
            tier: Subscription tier.

        Returns:
            Settings for the tier.
        """
        tier_settings = {
            TenantTier.FREE: cls(
                max_models=2,
                max_predictions_per_day=1000,
                max_api_calls_per_hour=100,
                retention_days=7,
                features_enabled=["drift_detection"],
            ),
            TenantTier.STARTER: cls(
                max_models=10,
                max_predictions_per_day=50000,
                max_api_calls_per_hour=500,
                retention_days=30,
                features_enabled=["drift_detection", "alerts", "api_access"],
            ),
            TenantTier.PROFESSIONAL: cls(
                max_models=50,
                max_predictions_per_day=500000,
                max_api_calls_per_hour=5000,
                retention_days=90,
                features_enabled=[
                    "drift_detection", "alerts", "api_access",
                    "remediation", "explainability", "custom_metrics",
                ],
            ),
            TenantTier.ENTERPRISE: cls(
                max_models=1000,
                max_predictions_per_day=10000000,
                max_api_calls_per_hour=50000,
                retention_days=365,
                features_enabled=[
                    "drift_detection", "alerts", "api_access",
                    "remediation", "explainability", "custom_metrics",
                    "sso", "audit_logs", "sla", "dedicated_support",
                ],
            ),
        }
        return tier_settings.get(tier, cls())


@dataclass
class Tenant:
    """Tenant in the multi-tenant system.

    Attributes:
        tenant_id: Unique identifier.
        name: Tenant name.
        status: Current status.
        tier: Subscription tier.
        settings: Tenant settings.
        created_at: Creation timestamp.
    """

    tenant_id: str
    name: str
    status: TenantStatus = TenantStatus.PENDING
    tier: TenantTier = TenantTier.FREE
    settings: TenantSettings = field(default_factory=TenantSettings)
    domain: str | None = None
    contact_email: str | None = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    trial_ends_at: datetime | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def create(
        cls,
        name: str,
        tier: TenantTier = TenantTier.FREE,
        contact_email: str | None = None,
        domain: str | None = None,
    ) -> "Tenant":
        """Create a new tenant.

        Args:
            name: Tenant name.
            tier: Subscription tier.
            contact_email: Contact email.
            domain: Custom domain.

        Returns:
            New tenant instance.
        """
        return cls(
            tenant_id=str(uuid4()),
            name=name,
            tier=tier,
            settings=TenantSettings.for_tier(tier),
            contact_email=contact_email,
            domain=domain,
            status=TenantStatus.ACTIVE,
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "tenant_id": self.tenant_id,
            "name": self.name,
            "status": self.status.value,
            "tier": self.tier.value,
            "domain": self.domain,
            "contact_email": self.contact_email,
            "created_at": self.created_at.isoformat(),
            "settings": {
                "max_models": self.settings.max_models,
                "max_predictions_per_day": self.settings.max_predictions_per_day,
                "retention_days": self.settings.retention_days,
                "features_enabled": self.settings.features_enabled,
            },
        }


class TenantManager:
    """Manager for tenant operations.

    Handles tenant lifecycle, settings, and isolation.

    Example:
        ```python
        manager = TenantManager(storage)

        # Create tenant
        tenant = await manager.create_tenant(
            name="Acme Corp",
            tier=TenantTier.PROFESSIONAL,
        )

        # Update settings
        await manager.update_settings(
            tenant.tenant_id,
            {"max_models": 100},
        )
        ```
    """

    def __init__(self, storage: Any) -> None:
        """Initialize tenant manager.

        Args:
            storage: Storage backend.
        """
        self.storage = storage
        self._cache: dict[str, Tenant] = {}

    async def create_tenant(
        self,
        name: str,
        tier: TenantTier = TenantTier.FREE,
        contact_email: str | None = None,
        domain: str | None = None,
        trial_days: int | None = None,
    ) -> Tenant:
        """Create a new tenant.

        Args:
            name: Tenant name.
            tier: Subscription tier.
            contact_email: Contact email.
            domain: Custom domain.
            trial_days: Optional trial period.

        Returns:
            Created tenant.
        """
        tenant = Tenant.create(name, tier, contact_email, domain)

        if trial_days:
            tenant.status = TenantStatus.TRIAL
            tenant.trial_ends_at = datetime.utcnow() + timedelta(days=trial_days)

        await self.storage.save_tenant(tenant)
        self._cache[tenant.tenant_id] = tenant

        logger.info(f"Created tenant: {tenant.tenant_id} ({name})")
        return tenant

    async def get_tenant(self, tenant_id: str) -> Tenant | None:
        """Get tenant by ID.

        Args:
            tenant_id: Tenant identifier.

        Returns:
            Tenant or None if not found.
        """
        if tenant_id in self._cache:
            return self._cache[tenant_id]

        tenant = await self.storage.get_tenant(tenant_id)
        if tenant:
            self._cache[tenant_id] = tenant
        return tenant

    async def get_tenant_by_domain(self, domain: str) -> Tenant | None:
        """Get tenant by custom domain.

        Args:
            domain: Custom domain.

        Returns:
            Tenant or None if not found.
        """
        return await self.storage.get_tenant_by_domain(domain)

    async def update_tenant(
        self,
        tenant_id: str,
        updates: dict[str, Any],
    ) -> Tenant | None:
        """Update tenant properties.

        Args:
            tenant_id: Tenant identifier.
            updates: Properties to update.

        Returns:
            Updated tenant or None.
        """
        tenant = await self.get_tenant(tenant_id)
        if not tenant:
            return None

        for key, value in updates.items():
            if hasattr(tenant, key):
                setattr(tenant, key, value)

        tenant.updated_at = datetime.utcnow()
        await self.storage.save_tenant(tenant)
        self._cache[tenant_id] = tenant

        logger.info(f"Updated tenant: {tenant_id}")
        return tenant

    async def update_settings(
        self,
        tenant_id: str,
        settings: dict[str, Any],
    ) -> Tenant | None:
        """Update tenant settings.

        Args:
            tenant_id: Tenant identifier.
            settings: Settings to update.

        Returns:
            Updated tenant or None.
        """
        tenant = await self.get_tenant(tenant_id)
        if not tenant:
            return None

        for key, value in settings.items():
            if hasattr(tenant.settings, key):
                setattr(tenant.settings, key, value)

        tenant.updated_at = datetime.utcnow()
        await self.storage.save_tenant(tenant)
        self._cache[tenant_id] = tenant

        return tenant

    async def upgrade_tier(
        self,
        tenant_id: str,
        new_tier: TenantTier,
    ) -> Tenant | None:
        """Upgrade tenant to a new tier.

        Args:
            tenant_id: Tenant identifier.
            new_tier: New subscription tier.

        Returns:
            Updated tenant or None.
        """
        tenant = await self.get_tenant(tenant_id)
        if not tenant:
            return None

        tenant.tier = new_tier
        tenant.settings = TenantSettings.for_tier(new_tier)

        # Clear trial status if upgrading
        if tenant.status == TenantStatus.TRIAL:
            tenant.status = TenantStatus.ACTIVE
            tenant.trial_ends_at = None

        tenant.updated_at = datetime.utcnow()
        await self.storage.save_tenant(tenant)
        self._cache[tenant_id] = tenant

        logger.info(f"Upgraded tenant {tenant_id} to {new_tier.value}")
        return tenant

    async def suspend_tenant(
        self,
        tenant_id: str,
        reason: str = "",
    ) -> Tenant | None:
        """Suspend a tenant.

        Args:
            tenant_id: Tenant identifier.
            reason: Suspension reason.

        Returns:
            Updated tenant or None.
        """
        tenant = await self.get_tenant(tenant_id)
        if not tenant:
            return None

        tenant.status = TenantStatus.SUSPENDED
        tenant.metadata["suspension_reason"] = reason
        tenant.metadata["suspended_at"] = datetime.utcnow().isoformat()
        tenant.updated_at = datetime.utcnow()

        await self.storage.save_tenant(tenant)
        self._cache[tenant_id] = tenant

        logger.warning(f"Suspended tenant {tenant_id}: {reason}")
        return tenant

    async def reactivate_tenant(self, tenant_id: str) -> Tenant | None:
        """Reactivate a suspended tenant.

        Args:
            tenant_id: Tenant identifier.

        Returns:
            Updated tenant or None.
        """
        tenant = await self.get_tenant(tenant_id)
        if not tenant or tenant.status != TenantStatus.SUSPENDED:
            return None

        tenant.status = TenantStatus.ACTIVE
        tenant.metadata.pop("suspension_reason", None)
        tenant.metadata.pop("suspended_at", None)
        tenant.updated_at = datetime.utcnow()

        await self.storage.save_tenant(tenant)
        self._cache[tenant_id] = tenant

        logger.info(f"Reactivated tenant {tenant_id}")
        return tenant

    async def delete_tenant(
        self,
        tenant_id: str,
        soft_delete: bool = True,
    ) -> bool:
        """Delete a tenant.

        Args:
            tenant_id: Tenant identifier.
            soft_delete: If True, mark as deleted; if False, permanently remove.

        Returns:
            True if successful.
        """
        tenant = await self.get_tenant(tenant_id)
        if not tenant:
            return False

        if soft_delete:
            tenant.status = TenantStatus.DELETED
            tenant.metadata["deleted_at"] = datetime.utcnow().isoformat()
            tenant.updated_at = datetime.utcnow()
            await self.storage.save_tenant(tenant)
        else:
            await self.storage.delete_tenant(tenant_id)

        self._cache.pop(tenant_id, None)
        logger.info(f"Deleted tenant {tenant_id} (soft={soft_delete})")
        return True

    async def list_tenants(
        self,
        status: TenantStatus | None = None,
        tier: TenantTier | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Tenant]:
        """List tenants with optional filters.

        Args:
            status: Filter by status.
            tier: Filter by tier.
            limit: Maximum results.
            offset: Results offset.

        Returns:
            List of tenants.
        """
        return await self.storage.list_tenants(
            status=status,
            tier=tier,
            limit=limit,
            offset=offset,
        )

    async def check_feature_enabled(
        self,
        tenant_id: str,
        feature: str,
    ) -> bool:
        """Check if a feature is enabled for tenant.

        Args:
            tenant_id: Tenant identifier.
            feature: Feature name.

        Returns:
            True if feature is enabled.
        """
        tenant = await self.get_tenant(tenant_id)
        if not tenant:
            return False

        return feature in tenant.settings.features_enabled

    async def is_active(self, tenant_id: str) -> bool:
        """Check if tenant is active.

        Args:
            tenant_id: Tenant identifier.

        Returns:
            True if tenant is active.
        """
        tenant = await self.get_tenant(tenant_id)
        if not tenant:
            return False

        # Check trial expiration
        if tenant.status == TenantStatus.TRIAL:
            if tenant.trial_ends_at and tenant.trial_ends_at < datetime.utcnow():
                return False

        return tenant.status in [TenantStatus.ACTIVE, TenantStatus.TRIAL]


# Import timedelta for create_tenant
from datetime import timedelta  # noqa: E402

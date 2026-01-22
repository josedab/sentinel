"""Resource quota management for multi-tenant system.

This module provides resource quota tracking and enforcement
for tenant resource usage limits.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)


class ResourceType(str, Enum):
    """Types of resources that can be quota'd."""

    MODELS = "models"
    PREDICTIONS_PER_DAY = "predictions_per_day"
    API_CALLS_PER_HOUR = "api_calls_per_hour"
    STORAGE_MB = "storage_mb"
    FEATURES_PER_MODEL = "features_per_model"
    ALERTS_PER_DAY = "alerts_per_day"
    USERS = "users"
    CUSTOM_ROLES = "custom_roles"


class QuotaExceededError(Exception):
    """Raised when a resource quota is exceeded."""

    def __init__(
        self,
        resource_type: ResourceType,
        tenant_id: str,
        current: int,
        limit: int,
    ) -> None:
        """Initialize error.

        Args:
            resource_type: Type of resource.
            tenant_id: Tenant that exceeded quota.
            current: Current usage.
            limit: Quota limit.
        """
        self.resource_type = resource_type
        self.tenant_id = tenant_id
        self.current = current
        self.limit = limit
        message = (
            f"Quota exceeded for {resource_type.value}: "
            f"{current}/{limit} for tenant {tenant_id}"
        )
        super().__init__(message)


@dataclass
class ResourceQuota:
    """Resource quota definition.

    Attributes:
        resource_type: Type of resource.
        limit: Maximum allowed usage.
        current_usage: Current usage level.
        reset_period: Period after which usage resets (if applicable).
        last_reset: Last reset timestamp.
    """

    resource_type: ResourceType
    limit: int
    current_usage: int = 0
    reset_period: timedelta | None = None
    last_reset: datetime = field(default_factory=datetime.utcnow)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def remaining(self) -> int:
        """Get remaining quota."""
        return max(0, self.limit - self.current_usage)

    @property
    def usage_percent(self) -> float:
        """Get usage as percentage."""
        if self.limit == 0:
            return 100.0
        return (self.current_usage / self.limit) * 100

    @property
    def is_exceeded(self) -> bool:
        """Check if quota is exceeded."""
        return self.current_usage >= self.limit

    def needs_reset(self) -> bool:
        """Check if quota needs to be reset."""
        if self.reset_period is None:
            return False
        return datetime.utcnow() - self.last_reset >= self.reset_period

    def reset(self) -> None:
        """Reset the quota usage."""
        self.current_usage = 0
        self.last_reset = datetime.utcnow()

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "resource_type": self.resource_type.value,
            "limit": self.limit,
            "current_usage": self.current_usage,
            "remaining": self.remaining,
            "usage_percent": self.usage_percent,
            "reset_period_seconds": (
                self.reset_period.total_seconds() if self.reset_period else None
            ),
            "last_reset": self.last_reset.isoformat(),
        }


@dataclass
class QuotaUsageRecord:
    """Record of quota usage change.

    Attributes:
        tenant_id: Tenant identifier.
        resource_type: Resource being used.
        amount: Usage amount (positive for increase, negative for decrease).
        timestamp: When usage occurred.
        operation_id: Optional operation identifier.
    """

    tenant_id: str
    resource_type: ResourceType
    amount: int
    timestamp: datetime = field(default_factory=datetime.utcnow)
    operation_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class QuotaManager:
    """Manager for tenant resource quotas.

    Handles quota tracking, enforcement, and usage monitoring.

    Example:
        ```python
        manager = QuotaManager(storage)

        # Check quota before operation
        if await manager.check_quota(tenant_id, ResourceType.MODELS):
            # Proceed with creating model
            await manager.increment_usage(tenant_id, ResourceType.MODELS)
        else:
            # Handle quota exceeded
            pass

        # Get quota status
        status = await manager.get_quota_status(tenant_id)
        ```
    """

    def __init__(self, storage: Any) -> None:
        """Initialize quota manager.

        Args:
            storage: Storage backend.
        """
        self.storage = storage
        self._cache: dict[str, dict[ResourceType, ResourceQuota]] = {}

    async def initialize_quotas(
        self,
        tenant_id: str,
        tier_limits: dict[ResourceType, int],
    ) -> dict[ResourceType, ResourceQuota]:
        """Initialize quotas for a new tenant.

        Args:
            tenant_id: Tenant identifier.
            tier_limits: Limits based on tenant tier.

        Returns:
            Created quotas.
        """
        quotas = {}

        # Define reset periods for time-based quotas
        reset_periods = {
            ResourceType.PREDICTIONS_PER_DAY: timedelta(days=1),
            ResourceType.API_CALLS_PER_HOUR: timedelta(hours=1),
            ResourceType.ALERTS_PER_DAY: timedelta(days=1),
        }

        for resource_type, limit in tier_limits.items():
            quota = ResourceQuota(
                resource_type=resource_type,
                limit=limit,
                reset_period=reset_periods.get(resource_type),
            )
            quotas[resource_type] = quota
            await self.storage.save_quota(tenant_id, quota)

        self._cache[tenant_id] = quotas
        logger.info(f"Initialized quotas for tenant {tenant_id}")
        return quotas

    async def get_quota(
        self,
        tenant_id: str,
        resource_type: ResourceType,
    ) -> ResourceQuota | None:
        """Get a specific quota for a tenant.

        Args:
            tenant_id: Tenant identifier.
            resource_type: Type of resource.

        Returns:
            Quota or None if not found.
        """
        # Check cache first
        if tenant_id in self._cache:
            if resource_type in self._cache[tenant_id]:
                quota = self._cache[tenant_id][resource_type]
                # Auto-reset if needed
                if quota.needs_reset():
                    quota.reset()
                    await self.storage.save_quota(tenant_id, quota)
                return quota

        quota = await self.storage.get_quota(tenant_id, resource_type)
        if quota:
            if tenant_id not in self._cache:
                self._cache[tenant_id] = {}
            # Auto-reset if needed
            if quota.needs_reset():
                quota.reset()
                await self.storage.save_quota(tenant_id, quota)
            self._cache[tenant_id][resource_type] = quota
        return quota

    async def check_quota(
        self,
        tenant_id: str,
        resource_type: ResourceType,
        amount: int = 1,
    ) -> bool:
        """Check if quota allows the operation.

        Args:
            tenant_id: Tenant identifier.
            resource_type: Type of resource.
            amount: Amount to check (default 1).

        Returns:
            True if quota allows the operation.
        """
        quota = await self.get_quota(tenant_id, resource_type)
        if not quota:
            # No quota defined, allow by default
            return True

        return quota.current_usage + amount <= quota.limit

    async def require_quota(
        self,
        tenant_id: str,
        resource_type: ResourceType,
        amount: int = 1,
    ) -> None:
        """Require quota to be available.

        Args:
            tenant_id: Tenant identifier.
            resource_type: Type of resource.
            amount: Amount to check.

        Raises:
            QuotaExceededError: If quota would be exceeded.
        """
        quota = await self.get_quota(tenant_id, resource_type)
        if not quota:
            return

        if quota.current_usage + amount > quota.limit:
            raise QuotaExceededError(
                resource_type=resource_type,
                tenant_id=tenant_id,
                current=quota.current_usage,
                limit=quota.limit,
            )

    async def increment_usage(
        self,
        tenant_id: str,
        resource_type: ResourceType,
        amount: int = 1,
        operation_id: str | None = None,
    ) -> ResourceQuota | None:
        """Increment quota usage.

        Args:
            tenant_id: Tenant identifier.
            resource_type: Type of resource.
            amount: Amount to increment.
            operation_id: Optional operation ID for tracking.

        Returns:
            Updated quota or None.
        """
        quota = await self.get_quota(tenant_id, resource_type)
        if not quota:
            return None

        quota.current_usage += amount
        await self.storage.save_quota(tenant_id, quota)

        # Record usage
        record = QuotaUsageRecord(
            tenant_id=tenant_id,
            resource_type=resource_type,
            amount=amount,
            operation_id=operation_id,
        )
        await self.storage.record_quota_usage(record)

        if tenant_id in self._cache:
            self._cache[tenant_id][resource_type] = quota

        return quota

    async def decrement_usage(
        self,
        tenant_id: str,
        resource_type: ResourceType,
        amount: int = 1,
        operation_id: str | None = None,
    ) -> ResourceQuota | None:
        """Decrement quota usage.

        Args:
            tenant_id: Tenant identifier.
            resource_type: Type of resource.
            amount: Amount to decrement.
            operation_id: Optional operation ID.

        Returns:
            Updated quota or None.
        """
        quota = await self.get_quota(tenant_id, resource_type)
        if not quota:
            return None

        quota.current_usage = max(0, quota.current_usage - amount)
        await self.storage.save_quota(tenant_id, quota)

        # Record usage (negative amount)
        record = QuotaUsageRecord(
            tenant_id=tenant_id,
            resource_type=resource_type,
            amount=-amount,
            operation_id=operation_id,
        )
        await self.storage.record_quota_usage(record)

        if tenant_id in self._cache:
            self._cache[tenant_id][resource_type] = quota

        return quota

    async def set_usage(
        self,
        tenant_id: str,
        resource_type: ResourceType,
        usage: int,
    ) -> ResourceQuota | None:
        """Set quota usage directly.

        Args:
            tenant_id: Tenant identifier.
            resource_type: Type of resource.
            usage: New usage value.

        Returns:
            Updated quota or None.
        """
        quota = await self.get_quota(tenant_id, resource_type)
        if not quota:
            return None

        quota.current_usage = max(0, usage)
        await self.storage.save_quota(tenant_id, quota)

        if tenant_id in self._cache:
            self._cache[tenant_id][resource_type] = quota

        return quota

    async def update_limit(
        self,
        tenant_id: str,
        resource_type: ResourceType,
        new_limit: int,
    ) -> ResourceQuota | None:
        """Update quota limit.

        Args:
            tenant_id: Tenant identifier.
            resource_type: Type of resource.
            new_limit: New limit value.

        Returns:
            Updated quota or None.
        """
        quota = await self.get_quota(tenant_id, resource_type)
        if not quota:
            return None

        quota.limit = new_limit
        await self.storage.save_quota(tenant_id, quota)

        if tenant_id in self._cache:
            self._cache[tenant_id][resource_type] = quota

        logger.info(
            f"Updated quota limit for tenant {tenant_id}: "
            f"{resource_type.value} = {new_limit}"
        )
        return quota

    async def reset_quota(
        self,
        tenant_id: str,
        resource_type: ResourceType,
    ) -> ResourceQuota | None:
        """Reset quota usage.

        Args:
            tenant_id: Tenant identifier.
            resource_type: Type of resource.

        Returns:
            Updated quota or None.
        """
        quota = await self.get_quota(tenant_id, resource_type)
        if not quota:
            return None

        quota.reset()
        await self.storage.save_quota(tenant_id, quota)

        if tenant_id in self._cache:
            self._cache[tenant_id][resource_type] = quota

        return quota

    async def get_quota_status(
        self,
        tenant_id: str,
    ) -> dict[ResourceType, dict[str, Any]]:
        """Get status of all quotas for a tenant.

        Args:
            tenant_id: Tenant identifier.

        Returns:
            Dictionary of quota statuses.
        """
        quotas = await self.storage.get_all_quotas(tenant_id)
        status = {}

        for quota in quotas:
            # Auto-reset if needed
            if quota.needs_reset():
                quota.reset()
                await self.storage.save_quota(tenant_id, quota)

            status[quota.resource_type] = quota.to_dict()

        return status

    async def get_usage_history(
        self,
        tenant_id: str,
        resource_type: ResourceType | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 100,
    ) -> list[QuotaUsageRecord]:
        """Get quota usage history.

        Args:
            tenant_id: Tenant identifier.
            resource_type: Optional resource filter.
            start_time: Start of time range.
            end_time: End of time range.
            limit: Maximum records to return.

        Returns:
            List of usage records.
        """
        return await self.storage.get_quota_usage_history(
            tenant_id=tenant_id,
            resource_type=resource_type,
            start_time=start_time,
            end_time=end_time,
            limit=limit,
        )

    async def check_all_quotas(
        self,
        tenant_id: str,
    ) -> dict[ResourceType, bool]:
        """Check all quotas for a tenant.

        Args:
            tenant_id: Tenant identifier.

        Returns:
            Dictionary of resource type to availability.
        """
        quotas = await self.storage.get_all_quotas(tenant_id)
        result = {}

        for quota in quotas:
            if quota.needs_reset():
                quota.reset()
                await self.storage.save_quota(tenant_id, quota)
            result[quota.resource_type] = not quota.is_exceeded

        return result

    async def get_near_limit_quotas(
        self,
        tenant_id: str,
        threshold_percent: float = 80.0,
    ) -> list[ResourceQuota]:
        """Get quotas that are near their limits.

        Args:
            tenant_id: Tenant identifier.
            threshold_percent: Percentage threshold.

        Returns:
            List of quotas near limit.
        """
        quotas = await self.storage.get_all_quotas(tenant_id)
        near_limit = []

        for quota in quotas:
            if quota.needs_reset():
                quota.reset()
                await self.storage.save_quota(tenant_id, quota)
            if quota.usage_percent >= threshold_percent:
                near_limit.append(quota)

        return near_limit

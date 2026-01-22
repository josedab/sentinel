"""Multi-tenant SaaS platform module for Sentinel.

This module provides multi-tenancy support including:
- Tenant management and isolation
- Role-Based Access Control (RBAC)
- Resource quotas and limits
- Usage tracking and metering
"""

from sentinel.multitenancy.tenant import (
    Tenant,
    TenantStatus,
    TenantTier,
    TenantManager,
    TenantSettings,
)
from sentinel.multitenancy.rbac import (
    Permission,
    Role,
    User,
    RBACManager,
    AccessDeniedError,
)
from sentinel.multitenancy.quotas import (
    ResourceType,
    ResourceQuota,
    QuotaManager,
    QuotaExceededError,
)
from sentinel.multitenancy.metering import (
    UsageMetric,
    UsageRecord,
    MeteringService,
)

__all__ = [
    # Tenant
    "Tenant",
    "TenantStatus",
    "TenantTier",
    "TenantManager",
    "TenantSettings",
    # RBAC
    "Permission",
    "Role",
    "User",
    "RBACManager",
    "AccessDeniedError",
    # Quotas
    "ResourceType",
    "ResourceQuota",
    "QuotaManager",
    "QuotaExceededError",
    # Metering
    "UsageMetric",
    "UsageRecord",
    "MeteringService",
]

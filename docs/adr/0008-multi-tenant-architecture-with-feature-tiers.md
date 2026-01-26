# ADR-0008: Multi-Tenant Architecture with Feature Tiers

## Status

Accepted

## Date

2024-04-01

## Context

Sentinel evolved from a single-tenant monitoring tool to a SaaS platform serving multiple organizations. This transition required:

1. **Data isolation**: Each tenant's models, predictions, and reports must be completely separate
2. **Resource management**: Prevent any tenant from consuming excessive resources
3. **Feature differentiation**: Different pricing tiers with different capabilities
4. **Access control**: Fine-grained permissions within each tenant
5. **Usage tracking**: Meter usage for billing and quota enforcement

### Business Requirements

- Support free tier for evaluation and small teams
- Offer professional tier with advanced features
- Enterprise tier with compliance, SSO, and dedicated support
- Self-service tenant provisioning
- Usage-based billing capability

## Decision

We implement a **multi-tenant architecture with tier-based feature gates and quota enforcement**.

### Tenant Model

```python
class TenantStatus(str, Enum):
    PENDING = "pending"    # Awaiting activation
    ACTIVE = "active"      # Fully operational
    TRIAL = "trial"        # Trial period
    SUSPENDED = "suspended"  # Temporarily disabled
    DELETED = "deleted"    # Soft-deleted

class TenantTier(str, Enum):
    FREE = "free"
    STARTER = "starter"
    PROFESSIONAL = "professional"
    ENTERPRISE = "enterprise"

@dataclass
class Tenant:
    tenant_id: str
    name: str
    status: TenantStatus
    tier: TenantTier
    settings: TenantSettings
    domain: str | None  # Custom domain for white-label
    contact_email: str
    created_at: datetime
    trial_ends_at: datetime | None
```

### Tier-Based Settings

```python
@dataclass
class TenantSettings:
    max_models: int
    max_predictions_per_day: int
    max_api_calls_per_hour: int
    retention_days: int
    features_enabled: list[str]
    custom_settings: dict[str, Any]

# Tier defaults
TIER_SETTINGS = {
    TenantTier.FREE: TenantSettings(
        max_models=2,
        max_predictions_per_day=1_000,
        max_api_calls_per_hour=100,
        retention_days=7,
        features_enabled=["drift_detection"],
    ),
    TenantTier.STARTER: TenantSettings(
        max_models=10,
        max_predictions_per_day=50_000,
        max_api_calls_per_hour=500,
        retention_days=30,
        features_enabled=[
            "drift_detection", "alerts", "api_access", "webhooks"
        ],
    ),
    TenantTier.PROFESSIONAL: TenantSettings(
        max_models=50,
        max_predictions_per_day=500_000,
        max_api_calls_per_hour=5_000,
        retention_days=90,
        features_enabled=[
            "drift_detection", "alerts", "api_access", "webhooks",
            "remediation", "explainability", "custom_metrics",
            "llm_monitoring", "custom_dashboards", "data_export"
        ],
    ),
    TenantTier.ENTERPRISE: TenantSettings(
        max_models=1_000,
        max_predictions_per_day=10_000_000,
        max_api_calls_per_hour=50_000,
        retention_days=365,
        features_enabled=["*"],  # All features
    ),
}
```

### Feature Capability Matrix

| Feature | Free | Starter | Professional | Enterprise |
|---------|------|---------|--------------|------------|
| Drift Detection | ✓ | ✓ | ✓ | ✓ |
| Alerts | - | ✓ | ✓ | ✓ |
| API Access | - | ✓ | ✓ | ✓ |
| Webhooks | - | ✓ | ✓ | ✓ |
| Remediation | - | - | ✓ | ✓ |
| Explainability | - | - | ✓ | ✓ |
| Custom Metrics | - | - | ✓ | ✓ |
| LLM Monitoring | - | - | ✓ | ✓ |
| Custom Dashboards | - | - | ✓ | ✓ |
| Data Export | - | - | ✓ | ✓ |
| SSO/SAML | - | - | - | ✓ |
| Audit Logs | - | - | - | ✓ |
| SLA | - | - | - | ✓ |
| Dedicated Support | - | - | - | ✓ |

### Data Isolation Strategy

We use **row-level isolation** as the default with support for schema-level:

```python
class IsolationMode(str, Enum):
    ROW = "row"        # tenant_id column on all tables
    SCHEMA = "schema"  # Separate schema per tenant (PostgreSQL)
    DATABASE = "database"  # Separate database per tenant

# Row-level isolation (default)
class SQLiteStorage(Storage):
    async def get_models(self, tenant_id: str) -> list[ModelConfig]:
        return await self._query(
            "SELECT * FROM models WHERE tenant_id = ?",
            (tenant_id,)
        )

# All queries include tenant_id filter
```

### Tenant Manager

```python
class TenantManager:
    async def create_tenant(
        self,
        name: str,
        tier: TenantTier,
        contact_email: str,
        trial_days: int | None = None,
    ) -> Tenant: ...

    async def upgrade_tier(
        self,
        tenant_id: str,
        new_tier: TenantTier,
    ) -> Tenant: ...

    async def suspend_tenant(
        self,
        tenant_id: str,
        reason: str,
    ) -> Tenant: ...

    async def check_feature_enabled(
        self,
        tenant_id: str,
        feature: str,
    ) -> bool: ...
```

### RBAC (Role-Based Access Control)

Fine-grained permissions within each tenant:

```python
class Permission(str, Enum):
    # Model permissions
    MODEL_CREATE = "model:create"
    MODEL_READ = "model:read"
    MODEL_UPDATE = "model:update"
    MODEL_DELETE = "model:delete"

    # Drift permissions
    DRIFT_READ = "drift:read"
    DRIFT_CONFIG = "drift:config"

    # Alert permissions
    ALERT_READ = "alert:read"
    ALERT_ACKNOWLEDGE = "alert:acknowledge"
    ALERT_CONFIG = "alert:config"

    # Remediation permissions
    REMEDIATION_READ = "remediation:read"
    REMEDIATION_EXECUTE = "remediation:execute"
    REMEDIATION_CONFIG = "remediation:config"

    # Admin
    ADMIN = "admin:all"

# Built-in roles
ROLES = {
    "viewer": [Permission.MODEL_READ, Permission.DRIFT_READ, Permission.ALERT_READ],
    "operator": [..., Permission.ALERT_ACKNOWLEDGE, Permission.REMEDIATION_EXECUTE],
    "developer": [..., Permission.MODEL_CREATE, Permission.DRIFT_CONFIG],
    "admin": [Permission.ADMIN],
}

# Permission check
class RBACManager:
    async def check_permission(
        self,
        user_id: str,
        permission: Permission,
        resource_id: str | None = None,
    ) -> bool: ...

    async def require_permission(
        self,
        user_id: str,
        permission: Permission,
        resource_id: str | None = None,
    ) -> None:
        if not await self.check_permission(user_id, permission, resource_id):
            raise AccessDeniedError(permission, user_id, resource_id)
```

### Quota Enforcement

```python
class QuotaManager:
    async def check_quota(
        self,
        tenant_id: str,
        resource: QuotaResource,
        requested: int = 1,
    ) -> QuotaCheckResult:
        tenant = await self._get_tenant(tenant_id)
        current = await self._get_current_usage(tenant_id, resource)
        limit = self._get_limit(tenant, resource)

        return QuotaCheckResult(
            allowed=current + requested <= limit,
            current=current,
            limit=limit,
            remaining=max(0, limit - current),
        )

class QuotaResource(str, Enum):
    MODELS = "models"
    PREDICTIONS_DAILY = "predictions_daily"
    API_CALLS_HOURLY = "api_calls_hourly"
    STORAGE_BYTES = "storage_bytes"
```

### Usage Metering

```python
class MeteringService:
    async def record(
        self,
        tenant_id: str,
        metric: UsageMetric,
        value: int,
        timestamp: datetime | None = None,
    ) -> None: ...

    async def get_usage(
        self,
        tenant_id: str,
        metric: UsageMetric,
        period: AggregationPeriod,
        start_time: datetime | None = None,
    ) -> UsageReport: ...

class UsageMetric(str, Enum):
    PREDICTIONS = "predictions"
    API_CALLS = "api_calls"
    DRIFT_CHECKS = "drift_checks"
    ALERTS_SENT = "alerts_sent"
    STORAGE_BYTES = "storage_bytes"
```

## Consequences

### Positive

- **SaaS-ready**: Complete multi-tenant infrastructure for commercial deployment
- **Flexible tiers**: Easy to add/modify tiers and features
- **Resource protection**: Quotas prevent noisy neighbor problems
- **Fine-grained access**: RBAC enables complex organizational structures
- **Billing-ready**: Metering provides data for usage-based billing

### Negative

- **Complexity**: Significant code surface for tenant management
- **Performance**: Every query must filter by tenant_id
- **Testing**: Must test tenant isolation thoroughly
- **Migration**: Single-tenant deployments need migration path

### Mitigations

- **Default tenant**: Single-tenant mode uses "default" tenant transparently
- **Index optimization**: Composite indexes include tenant_id
- **Isolation tests**: Integration tests verify cross-tenant isolation
- **Migration tools**: Scripts to migrate single-tenant to multi-tenant

## Alternatives Considered

### Single-Tenant Only

**Rejected** because:
- Limits commercial viability
- Each customer needs separate deployment
- Higher operational overhead

### Schema-per-Tenant Only

**Rejected as default** because:
- PostgreSQL-specific
- Migration complexity when adding tenants
- Query complexity for cross-tenant analytics

**Kept as option** for enterprise customers requiring stronger isolation.

### Database-per-Tenant

**Kept as enterprise option** because:
- Maximum isolation for compliance
- Performance isolation
- Complex to manage at scale

### Kubernetes Namespace Isolation

**Considered** because:
- Infrastructure-level isolation
- Good for enterprise deployments

**Not adopted** because:
- Requires Kubernetes expertise
- Higher infrastructure cost
- Row-level sufficient for most cases

## Configuration

```bash
# Enable multi-tenancy
SENTINEL_MULTITENANCY_ENABLED=true

# Default tenant for single-tenant mode
SENTINEL_DEFAULT_TENANT_ID=default

# Isolation mode
SENTINEL_ISOLATION_MODE=row  # row, schema, database

# Trial settings
SENTINEL_TRIAL_DAYS_DEFAULT=14
SENTINEL_TRIAL_FEATURES=drift_detection,alerts,api_access
```

## References

- [Multi-Tenant SaaS Patterns](https://docs.microsoft.com/en-us/azure/architecture/guide/multitenant/overview)
- [Row-Level Security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
- [RBAC Design Patterns](https://en.wikipedia.org/wiki/Role-based_access_control)
- [SaaS Tenant Isolation Strategies](https://aws.amazon.com/blogs/apn/multi-tenant-saas-isolation-strategies/)

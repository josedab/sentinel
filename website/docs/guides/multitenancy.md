# Multitenancy

Sentinel supports multi-tenant deployments for SaaS providers and enterprise organizations. This guide covers tenant management, configuration, and isolation.

## Overview

Multitenancy in Sentinel provides:

- **Tenant Isolation** - Complete data and configuration separation between tenants
- **Subscription Tiers** - Different feature sets and limits based on plan
- **Custom Settings** - Per-tenant configuration for monitoring behavior
- **Domain Mapping** - Custom domain support for white-label deployments

```mermaid
flowchart TB
    subgraph Tenants
        T1[Tenant A<br/>Enterprise]
        T2[Tenant B<br/>Professional]
        T3[Tenant C<br/>Free]
    end

    subgraph "Tenant A Resources"
        A1[Models]
        A2[Predictions]
        A3[Drift Reports]
        A4[Alerts]
        A5[Users]
    end

    subgraph "Tenant B Resources"
        B1[Models]
        B2[Predictions]
        B3[Drift Reports]
    end

    subgraph "Tenant C Resources"
        C1[Models]
        C2[Predictions]
    end

    T1 --> A1 & A2 & A3 & A4 & A5
    T2 --> B1 & B2 & B3
    T3 --> C1 & C2

    subgraph "Isolation Layer"
        IL[TenantManager]
    end

    IL -.-> Tenants
```

## Quick Start

### Create a Tenant

```python
from sentinel.multitenancy import TenantManager, TenantTier

# Initialize manager
manager = TenantManager(storage)

# Create a new tenant
tenant = await manager.create_tenant(
    name="Acme Corporation",
    tier=TenantTier.PROFESSIONAL,
    contact_email="admin@acme.com",
    domain="acme.sentinel.io",
)

print(f"Tenant ID: {tenant.tenant_id}")
print(f"Status: {tenant.status}")
print(f"Features: {tenant.settings.features_enabled}")
```

### Tenant Tiers

Sentinel provides four subscription tiers with different capabilities:

| Feature | Free | Starter | Professional | Enterprise |
|---------|------|---------|--------------|------------|
| Max Models | 2 | 10 | 50 | 1000 |
| Predictions/Day | 1,000 | 50,000 | 500,000 | 10,000,000 |
| API Calls/Hour | 100 | 500 | 5,000 | 50,000 |
| Data Retention | 7 days | 30 days | 90 days | 365 days |
| Drift Detection | ✓ | ✓ | ✓ | ✓ |
| Alerts | - | ✓ | ✓ | ✓ |
| API Access | - | ✓ | ✓ | ✓ |
| Remediation | - | - | ✓ | ✓ |
| Explainability | - | - | ✓ | ✓ |
| Custom Metrics | - | - | ✓ | ✓ |
| SSO | - | - | - | ✓ |
| Audit Logs | - | - | - | ✓ |
| SLA | - | - | - | ✓ |
| Dedicated Support | - | - | - | ✓ |

### Configure Tier Settings

```python
from sentinel.multitenancy.tenant import TenantSettings, TenantTier

# Get default settings for a tier
settings = TenantSettings.for_tier(TenantTier.PROFESSIONAL)

print(settings.max_models)          # 50
print(settings.max_predictions_per_day)  # 500000
print(settings.retention_days)      # 90
print(settings.features_enabled)    # ['drift_detection', 'alerts', ...]
```

## Tenant Management

### Tenant Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Pending: Create
    Pending --> Active: Activate
    Pending --> Trial: Start Trial
    Trial --> Active: Convert
    Trial --> Suspended: Trial Expired
    Active --> Suspended: Suspend
    Suspended --> Active: Reactivate
    Active --> Deleted: Delete
    Suspended --> Deleted: Delete
    Deleted --> [*]
```

### Create with Trial

```python
# Create tenant with 14-day trial
tenant = await manager.create_tenant(
    name="New Customer",
    tier=TenantTier.PROFESSIONAL,
    contact_email="contact@example.com",
    trial_days=14,
)

print(tenant.status)  # TenantStatus.TRIAL
print(tenant.trial_ends_at)  # datetime 14 days from now
```

### Upgrade Tenant Tier

```python
# Upgrade to enterprise
upgraded = await manager.upgrade_tier(
    tenant_id=tenant.tenant_id,
    new_tier=TenantTier.ENTERPRISE,
)

print(upgraded.tier)  # TenantTier.ENTERPRISE
print(upgraded.settings.features_enabled)  # All enterprise features
```

### Update Settings

```python
# Customize tenant settings
await manager.update_settings(
    tenant_id=tenant.tenant_id,
    settings={
        "max_models": 100,  # Override default
        "retention_days": 180,
        "custom_settings": {
            "default_alert_channel": "slack",
            "timezone": "America/New_York",
        },
    },
)
```

### Suspend and Reactivate

```python
# Suspend tenant (e.g., payment failure)
await manager.suspend_tenant(
    tenant_id=tenant.tenant_id,
    reason="Payment failed",
)

# Later, reactivate
await manager.reactivate_tenant(tenant_id=tenant.tenant_id)
```

### Delete Tenant

```python
# Soft delete (marks as deleted, retains data)
await manager.delete_tenant(tenant.tenant_id, soft_delete=True)

# Hard delete (permanently removes all data)
await manager.delete_tenant(tenant.tenant_id, soft_delete=False)
```

## Tenant Isolation

### Request Context

Every API request includes tenant context:

```python
from sentinel.multitenancy import get_current_tenant

# In an API endpoint
@app.get("/api/v1/models")
async def list_models(request: Request):
    tenant = get_current_tenant(request)

    # Only returns models for this tenant
    models = await storage.list_models(tenant_id=tenant.tenant_id)
    return models
```

### Middleware Configuration

```python
from fastapi import FastAPI
from sentinel.multitenancy.middleware import TenantMiddleware

app = FastAPI()

# Add tenant middleware
app.add_middleware(
    TenantMiddleware,
    tenant_manager=tenant_manager,
    header_name="X-Tenant-ID",  # Or extract from JWT/subdomain
)
```

### Database-Level Isolation

Sentinel supports multiple isolation strategies:

**1. Schema-per-Tenant** (PostgreSQL)
```python
# Each tenant gets a separate schema
storage = PostgreSQLStorage(
    connection_string="...",
    isolation_mode="schema",
)
```

**2. Row-Level Isolation** (Default)
```python
# Tenant ID column on all tables
storage = SQLiteStorage(
    path="sentinel.db",
    isolation_mode="row",
)
```

**3. Database-per-Tenant** (Enterprise)
```python
# Separate databases for maximum isolation
storage = MultiDatabaseStorage(
    base_connection="...",
    isolation_mode="database",
)
```

## Feature Flags

Control feature access per tenant:

```python
# Check if feature is enabled
if await manager.check_feature_enabled(tenant_id, "remediation"):
    # Enable remediation UI/API
    pass

if await manager.check_feature_enabled(tenant_id, "audit_logs"):
    # Log audit events
    pass
```

### Enable/Disable Features

```python
# Enable a feature for a specific tenant
tenant = await manager.get_tenant(tenant_id)
tenant.settings.features_enabled.append("custom_dashboards")
await manager.update_settings(tenant_id, {
    "features_enabled": tenant.settings.features_enabled
})
```

## Custom Domains

Support white-label deployments with custom domains:

```python
# Create tenant with custom domain
tenant = await manager.create_tenant(
    name="Partner Corp",
    tier=TenantTier.ENTERPRISE,
    domain="ml-monitor.partnercorp.com",
)

# Resolve tenant from request domain
tenant = await manager.get_tenant_by_domain("ml-monitor.partnercorp.com")
```

### Domain Verification

```python
# Generate verification token
token = await manager.generate_domain_verification(tenant_id, domain)
# Returns: sentinel-verify=abc123xyz

# After DNS TXT record added, verify
verified = await manager.verify_domain(tenant_id, domain)
```

## API Usage

### Create Tenant via API

```http
POST /api/v1/admin/tenants
Content-Type: application/json
Authorization: Bearer <admin-token>

{
  "name": "New Customer",
  "tier": "professional",
  "contact_email": "admin@newcustomer.com",
  "trial_days": 14
}
```

### Get Tenant Details

```http
GET /api/v1/admin/tenants/{tenant_id}
Authorization: Bearer <admin-token>
```

### Update Tenant

```http
PATCH /api/v1/admin/tenants/{tenant_id}
Content-Type: application/json
Authorization: Bearer <admin-token>

{
  "settings": {
    "max_models": 100
  }
}
```

### List Tenants

```http
GET /api/v1/admin/tenants?status=active&tier=professional&limit=50
Authorization: Bearer <admin-token>
```

## Configuration

### Environment Variables

```bash
# Enable multitenancy
SENTINEL_MULTITENANCY_ENABLED=true

# Default tenant for single-tenant mode
SENTINEL_DEFAULT_TENANT_ID=default

# Isolation mode
SENTINEL_ISOLATION_MODE=row  # row, schema, database

# Trial settings
SENTINEL_TRIAL_DAYS_DEFAULT=14
SENTINEL_TRIAL_FEATURES=drift_detection,alerts,api_access
```

### Tenant Settings Schema

```yaml
# Example tenant configuration
tenant:
  max_models: 50
  max_predictions_per_day: 500000
  max_api_calls_per_hour: 5000
  retention_days: 90
  features_enabled:
    - drift_detection
    - alerts
    - api_access
    - remediation
    - explainability
  custom_settings:
    default_drift_threshold_warning: 0.1
    default_drift_threshold_critical: 0.2
    timezone: "UTC"
    date_format: "ISO8601"
```

## Best Practices

### 1. Always Validate Tenant Context

```python
async def process_request(request: Request, model_id: str):
    tenant = get_current_tenant(request)

    # Verify model belongs to tenant
    model = await storage.get_model(model_id)
    if model.tenant_id != tenant.tenant_id:
        raise HTTPException(403, "Access denied")

    # Process request
    ...
```

### 2. Use Tenant-Scoped Queries

```python
# Good - explicit tenant scoping
models = await storage.list_models(
    tenant_id=tenant.tenant_id,
    limit=100,
)

# Bad - could leak data across tenants
models = await storage.list_models(limit=100)
```

### 3. Handle Tenant Suspension Gracefully

```python
async def middleware(request: Request, call_next):
    tenant = get_current_tenant(request)

    if tenant.status == TenantStatus.SUSPENDED:
        return JSONResponse(
            status_code=402,
            content={
                "error": "account_suspended",
                "message": "Your account has been suspended",
                "contact": "support@sentinel.io",
            }
        )

    return await call_next(request)
```

### 4. Monitor Tenant Usage

```python
from sentinel.multitenancy.metering import MeteringService

metering = MeteringService(storage)

# Track usage
await metering.record(
    tenant_id=tenant.tenant_id,
    metric=UsageMetric.PREDICTIONS,
    value=1,
)

# Get usage report
usage = await metering.get_usage(
    tenant_id=tenant.tenant_id,
    period=AggregationPeriod.MONTHLY,
)
```

## Related Documentation

- [RBAC Guide](/docs/guides/rbac) - Role-based access control
- [Configuration](/docs/configuration/tenants) - Tenant configuration reference

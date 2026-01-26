# Tenant Configuration

This reference documents all tenant configuration options in Sentinel.

## Tenant Settings

### TenantSettings Class

```python
from sentinel.multitenancy.tenant import TenantSettings

settings = TenantSettings(
    max_models=50,
    max_predictions_per_day=500000,
    max_api_calls_per_hour=5000,
    retention_days=90,
    features_enabled=["drift_detection", "alerts", "api_access"],
    custom_settings={},
)
```

### Configuration Options

| Setting | Type | Default | Description |
|---------|------|---------|-------------|
| `max_models` | int | 5 | Maximum number of models tenant can create |
| `max_predictions_per_day` | int | 10000 | Daily prediction logging limit |
| `max_api_calls_per_hour` | int | 1000 | Hourly API rate limit |
| `retention_days` | int | 30 | Days to retain prediction data |
| `features_enabled` | list[str] | ["drift_detection", "alerts"] | Enabled feature flags |
| `custom_settings` | dict | {} | Tenant-specific key-value settings |

## Tier Defaults

### Free Tier

```python
TenantSettings(
    max_models=2,
    max_predictions_per_day=1000,
    max_api_calls_per_hour=100,
    retention_days=7,
    features_enabled=["drift_detection"],
)
```

### Starter Tier

```python
TenantSettings(
    max_models=10,
    max_predictions_per_day=50000,
    max_api_calls_per_hour=500,
    retention_days=30,
    features_enabled=[
        "drift_detection",
        "alerts",
        "api_access",
    ],
)
```

### Professional Tier

```python
TenantSettings(
    max_models=50,
    max_predictions_per_day=500000,
    max_api_calls_per_hour=5000,
    retention_days=90,
    features_enabled=[
        "drift_detection",
        "alerts",
        "api_access",
        "remediation",
        "explainability",
        "custom_metrics",
    ],
)
```

### Enterprise Tier

```python
TenantSettings(
    max_models=1000,
    max_predictions_per_day=10000000,
    max_api_calls_per_hour=50000,
    retention_days=365,
    features_enabled=[
        "drift_detection",
        "alerts",
        "api_access",
        "remediation",
        "explainability",
        "custom_metrics",
        "sso",
        "audit_logs",
        "sla",
        "dedicated_support",
    ],
)
```

## Feature Flags

### Available Features

| Feature | Description | Tiers |
|---------|-------------|-------|
| `drift_detection` | Basic drift detection | All |
| `alerts` | Alert channels and notifications | Starter+ |
| `api_access` | REST API access | Starter+ |
| `remediation` | Automated remediation | Professional+ |
| `explainability` | Model explainability | Professional+ |
| `custom_metrics` | Custom metric definitions | Professional+ |
| `sso` | Single Sign-On | Enterprise |
| `audit_logs` | Full audit trail | Enterprise |
| `sla` | SLA guarantees | Enterprise |
| `dedicated_support` | Dedicated support channel | Enterprise |
| `llm_monitoring` | LLM/GenAI monitoring | Professional+ |
| `multitenancy` | Sub-tenant management | Enterprise |
| `custom_dashboards` | Custom dashboard creation | Professional+ |
| `data_export` | Bulk data export | Professional+ |
| `webhooks` | Webhook integrations | Starter+ |

### Check Feature Access

```python
from sentinel.multitenancy import TenantManager

manager = TenantManager(storage)

# Check if feature is enabled
if await manager.check_feature_enabled(tenant_id, "remediation"):
    # Show remediation UI
    pass

# Check multiple features
features_needed = ["drift_detection", "alerts", "remediation"]
enabled = {
    f: await manager.check_feature_enabled(tenant_id, f)
    for f in features_needed
}
```

## Custom Settings

Custom settings allow tenant-specific configuration:

```python
# Set custom settings
await manager.update_settings(
    tenant_id=tenant.tenant_id,
    settings={
        "custom_settings": {
            # Drift detection defaults
            "default_drift_threshold_warning": 0.1,
            "default_drift_threshold_critical": 0.2,

            # Alert settings
            "default_alert_channel": "slack",
            "alert_cooldown_minutes": 15,

            # Display settings
            "timezone": "America/New_York",
            "date_format": "YYYY-MM-DD",

            # Integration settings
            "mlflow_tracking_uri": "https://mlflow.company.com",
            "prometheus_remote_write_url": "https://prometheus.company.com/write",
        }
    }
)
```

### Common Custom Settings

| Setting | Type | Description |
|---------|------|-------------|
| `default_drift_threshold_warning` | float | Default warning threshold for new models |
| `default_drift_threshold_critical` | float | Default critical threshold for new models |
| `default_alert_channel` | str | Default channel for new alerts |
| `alert_cooldown_minutes` | int | Minimum time between duplicate alerts |
| `timezone` | str | IANA timezone for displays |
| `date_format` | str | Date format string |
| `mlflow_tracking_uri` | str | MLflow server URL |
| `prometheus_remote_write_url` | str | Prometheus remote write endpoint |
| `slack_workspace_id` | str | Slack workspace for integrations |
| `pagerduty_service_id` | str | PagerDuty service for escalations |

## Tenant Model

### Tenant Fields

```python
from sentinel.multitenancy.tenant import Tenant, TenantStatus, TenantTier

tenant = Tenant(
    tenant_id="uuid",              # Unique identifier
    name="Acme Corp",              # Display name
    status=TenantStatus.ACTIVE,    # Current status
    tier=TenantTier.PROFESSIONAL,  # Subscription tier
    settings=TenantSettings(...),  # Configuration
    domain="acme.sentinel.io",     # Custom domain (optional)
    contact_email="admin@acme.com",# Contact email
    created_at=datetime.utcnow(),  # Creation time
    updated_at=datetime.utcnow(),  # Last update
    trial_ends_at=None,            # Trial expiration (if trial)
    metadata={},                   # Additional metadata
)
```

### Tenant Status

| Status | Description |
|--------|-------------|
| `PENDING` | Awaiting activation |
| `ACTIVE` | Fully operational |
| `TRIAL` | In trial period |
| `SUSPENDED` | Temporarily disabled |
| `DELETED` | Soft-deleted |

### Tenant Tier

| Tier | Description |
|------|-------------|
| `FREE` | Free tier with basic features |
| `STARTER` | Entry-level paid tier |
| `PROFESSIONAL` | Full-featured tier |
| `ENTERPRISE` | Enterprise tier with all features |

## Environment Variables

Configure multitenancy via environment:

```bash
# Enable multitenancy mode
SENTINEL_MULTITENANCY_ENABLED=true

# Default tenant for single-tenant deployments
SENTINEL_DEFAULT_TENANT_ID=default

# Isolation mode (row, schema, database)
SENTINEL_TENANT_ISOLATION_MODE=row

# Trial configuration
SENTINEL_TRIAL_DAYS_DEFAULT=14
SENTINEL_TRIAL_FEATURES=drift_detection,alerts,api_access

# Tier limits (override defaults)
SENTINEL_FREE_MAX_MODELS=2
SENTINEL_FREE_MAX_PREDICTIONS_DAY=1000
SENTINEL_STARTER_MAX_MODELS=10
SENTINEL_STARTER_MAX_PREDICTIONS_DAY=50000
SENTINEL_PROFESSIONAL_MAX_MODELS=50
SENTINEL_PROFESSIONAL_MAX_PREDICTIONS_DAY=500000

# Feature flag defaults
SENTINEL_DEFAULT_FEATURES=drift_detection,alerts
```

## Configuration File

For complex configurations, use YAML:

```yaml
# config/tenants.yaml

multitenancy:
  enabled: true
  isolation_mode: row

tiers:
  free:
    max_models: 2
    max_predictions_per_day: 1000
    max_api_calls_per_hour: 100
    retention_days: 7
    features:
      - drift_detection

  starter:
    max_models: 10
    max_predictions_per_day: 50000
    max_api_calls_per_hour: 500
    retention_days: 30
    features:
      - drift_detection
      - alerts
      - api_access
      - webhooks

  professional:
    max_models: 50
    max_predictions_per_day: 500000
    max_api_calls_per_hour: 5000
    retention_days: 90
    features:
      - drift_detection
      - alerts
      - api_access
      - webhooks
      - remediation
      - explainability
      - custom_metrics
      - llm_monitoring
      - custom_dashboards
      - data_export

  enterprise:
    max_models: 1000
    max_predictions_per_day: 10000000
    max_api_calls_per_hour: 50000
    retention_days: 365
    features:
      - "*"  # All features

trial:
  default_days: 14
  tier: professional
  features:
    - drift_detection
    - alerts
    - api_access
    - remediation

defaults:
  drift_threshold_warning: 0.1
  drift_threshold_critical: 0.2
  alert_cooldown_minutes: 15
```

## API Configuration

### Create Tenant with Settings

```http
POST /api/v1/admin/tenants
Content-Type: application/json
Authorization: Bearer <admin-token>

{
  "name": "New Tenant",
  "tier": "professional",
  "contact_email": "admin@newtenant.com",
  "settings": {
    "max_models": 100,
    "retention_days": 180,
    "custom_settings": {
      "timezone": "Europe/London"
    }
  }
}
```

### Update Tenant Settings

```http
PATCH /api/v1/admin/tenants/{tenant_id}/settings
Content-Type: application/json
Authorization: Bearer <admin-token>

{
  "max_models": 200,
  "features_enabled": [
    "drift_detection",
    "alerts",
    "api_access",
    "remediation",
    "custom_dashboards"
  ],
  "custom_settings": {
    "default_alert_channel": "pagerduty"
  }
}
```

### Get Tenant Configuration

```http
GET /api/v1/admin/tenants/{tenant_id}
Authorization: Bearer <admin-token>

Response:
{
  "tenant_id": "uuid",
  "name": "Tenant Name",
  "tier": "professional",
  "status": "active",
  "settings": {
    "max_models": 100,
    "max_predictions_per_day": 500000,
    "retention_days": 180,
    "features_enabled": ["..."],
    "custom_settings": {"..."}
  }
}
```

## Related Documentation

- [Multitenancy Guide](/docs/guides/multitenancy) - Multi-tenant setup
- [RBAC Guide](/docs/guides/rbac) - Access control
- [Environment Variables](/docs/configuration/environment-variables) - All configuration options

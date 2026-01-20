# Configuration

Sentinel can be configured through environment variables or programmatically.

## Environment Variables

### API Configuration

```bash
# Server settings
export SENTINEL_API_HOST=0.0.0.0
export SENTINEL_API_PORT=8000
export SENTINEL_API_KEY=your-api-key

# Debug mode
export SENTINEL_DEBUG=false
export SENTINEL_LOG_LEVEL=INFO
```

### Storage Configuration

```bash
# SQLite storage path
export SENTINEL_STORAGE_SQLITE_PATH=sentinel.db
```

### Drift Detection

```bash
# Default thresholds
export SENTINEL_DRIFT_WARNING_THRESHOLD=0.1
export SENTINEL_DRIFT_CRITICAL_THRESHOLD=0.2

# Minimum samples required for drift detection
export SENTINEL_MIN_SAMPLES_FOR_DRIFT=100
```

### Alerting

```bash
# Slack
export SENTINEL_SLACK_WEBHOOK_URL=https://hooks.slack.com/services/...

# Email (SMTP)
export SENTINEL_SMTP_HOST=smtp.gmail.com
export SENTINEL_SMTP_PORT=587
export SENTINEL_SMTP_USERNAME=alerts@example.com
export SENTINEL_SMTP_PASSWORD=your-password
export SENTINEL_ALERT_EMAILS=admin@example.com,team@example.com
```

## Programmatic Configuration

```python
from sentinel.core.config import (
    SentinelConfig,
    APIConfig,
    DriftConfig,
    StorageConfig,
    set_config,
)

config = SentinelConfig(
    api=APIConfig(
        host="0.0.0.0",
        port=8000,
        api_key="your-api-key",
    ),
    drift=DriftConfig(
        default_warning_threshold=0.1,
        default_critical_threshold=0.2,
        min_samples_for_drift=100,
    ),
    storage=StorageConfig(
        sqlite_path="sentinel.db",
    ),
    debug=False,
    log_level="INFO",
)

set_config(config)
```

## Per-Model Configuration

Each model can have its own configuration that overrides global defaults:

```python
from sentinel.sdk import SentinelClient

client = SentinelClient("http://localhost:8000")

model = client.register_model(
    name="my-model",
    features=[...],
    # Per-model settings
    drift_check_interval_minutes=30,
    min_samples_for_drift=50,
    warning_threshold=0.15,
    critical_threshold=0.25,
    alert_on_warning=True,
    alert_on_critical=True,
    alert_channels=["slack", "email"],
)
```

## Alert Channel Configuration

### Slack

```python
from sentinel.alerts.slack import SlackChannel

slack = SlackChannel(
    webhook_url="https://hooks.slack.com/services/...",
    channel="#ml-alerts",  # Optional override
    username="Sentinel Bot",
    icon_emoji=":robot:",
)
```

### Email

```python
from sentinel.alerts.email import EmailChannel

email = EmailChannel(
    smtp_host="smtp.gmail.com",
    smtp_port=587,
    username="alerts@example.com",
    password="your-password",
    from_email="sentinel@example.com",
    to_emails=["admin@example.com", "team@example.com"],
    use_tls=True,
)
```

### Webhook

```python
from sentinel.alerts.webhook import WebhookChannel

webhook = WebhookChannel(
    url="https://your-service.com/webhook",
    headers={"Authorization": "Bearer token"},
    timeout=10.0,
    include_metadata=True,
)
```

## Next Steps

- [Core Concepts](../user-guide/concepts.md) - Understand drift detection
- [Alerting Guide](../user-guide/alerting.md) - Set up notifications

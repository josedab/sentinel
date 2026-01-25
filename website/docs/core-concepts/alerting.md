---
sidebar_position: 5
title: Alerting
description: Configure alerts for drift detection via Slack, PagerDuty, email, and webhooks.
---

# Alerting

Sentinel can notify you when drift is detected through multiple alert channels.

## Alert Severity Levels

| Level | Trigger | Default Action |
|-------|---------|----------------|
| **Info** | Drift score above baseline | Log only |
| **Warning** | Drift score ≥ warning threshold (0.1) | Optional notification |
| **Critical** | Drift score ≥ critical threshold (0.2) | Immediate notification |

## Alert Lifecycle

```
┌─────────┐     ┌───────────┐     ┌──────────────┐     ┌────────────┐
│ Drift   │────▶│  Alert    │────▶│ Notification │────▶│ Acknowledge│
│ Detected│     │  Created  │     │    Sent      │     │  or Expire │
└─────────┘     └───────────┘     └──────────────┘     └────────────┘
```

## Configuring Alerts

### Enable Alerts on Model

```python
client.update_model(
    model_id=model.id,
    alert_on_warning=True,   # Alert on warning level
    alert_on_critical=True,  # Alert on critical level
)
```

### Slack Integration

```python
from sentinel.alerts import SlackChannel

# Method 1: Using environment variable
# Set SENTINEL_SLACK_WEBHOOK_URL=https://hooks.slack.com/...

# Method 2: Explicit configuration
slack = SlackChannel(
    webhook_url="https://hooks.slack.com/services/T00000000/B00000000/XXXXXXXX",
    channel="#ml-alerts",  # Optional, uses webhook default if not specified
)

client.update_model(
    model_id=model.id,
    alert_channels=[slack],
)
```

Example Slack message:

```
🚨 Critical Drift Alert

Model: fraud-detector v1.0.0
Status: critical
Overall Score: 0.35

Drifted Features:
• transaction_amount: 0.42 (critical)
• merchant_category: 0.28 (critical)

Dashboard: https://sentinel.example.com/models/abc123
```

### PagerDuty Integration

```python
from sentinel.alerts import PagerDutyChannel

pagerduty = PagerDutyChannel(
    routing_key="YOUR_PAGERDUTY_ROUTING_KEY",
    severity_mapping={
        "warning": "warning",
        "critical": "critical",
    },
)

client.update_model(
    model_id=model.id,
    alert_channels=[pagerduty],
)
```

### Email Alerts

```python
from sentinel.alerts import EmailChannel

email = EmailChannel(
    smtp_host="smtp.gmail.com",
    smtp_port=587,
    smtp_user="alerts@yourcompany.com",
    smtp_password="app-password",
    from_address="sentinel@yourcompany.com",
    to_addresses=["ml-team@yourcompany.com"],
)

client.update_model(
    model_id=model.id,
    alert_channels=[email],
)
```

### Webhook Integration

For custom integrations:

```python
from sentinel.alerts import WebhookChannel

webhook = WebhookChannel(
    url="https://api.yourservice.com/alerts",
    method="POST",
    headers={
        "Authorization": "Bearer YOUR_TOKEN",
        "Content-Type": "application/json",
    },
)

client.update_model(
    model_id=model.id,
    alert_channels=[webhook],
)
```

Webhook payload format:

```json
{
  "alert_id": "alert-123",
  "model_id": "model-456",
  "model_name": "fraud-detector",
  "model_version": "1.0.0",
  "severity": "critical",
  "title": "Critical drift detected in fraud-detector",
  "message": "Drift score 0.35 exceeds critical threshold 0.2",
  "timestamp": "2024-01-15T10:30:00Z",
  "drift_report": {
    "overall_status": "critical",
    "overall_score": 0.35,
    "feature_results": [
      {
        "feature_name": "transaction_amount",
        "drift_score": 0.42,
        "status": "critical"
      }
    ]
  }
}
```

## Multiple Alert Channels

Configure multiple channels for redundancy:

```python
client.update_model(
    model_id=model.id,
    alert_channels=[
        SlackChannel(webhook_url="..."),
        PagerDutyChannel(routing_key="..."),
        EmailChannel(...),
    ],
)
```

## Alert Deduplication

Sentinel prevents alert spam:

- Same model/severity combination: 1 alert per hour
- Escalation: Warning → Critical sends new alert immediately
- De-escalation: Critical → Warning does not trigger new alert

Configure deduplication:

```python
client.update_model(
    model_id=model.id,
    alert_cooldown_minutes=60,  # Default: 60 minutes
)
```

## Managing Alerts

### List Alerts

```python
# Get all unacknowledged alerts
alerts = client.list_alerts(acknowledged=False)

for alert in alerts:
    print(f"[{alert.severity}] {alert.title}")
    print(f"  Model: {alert.model_id}")
    print(f"  Time: {alert.created_at}")
```

### Acknowledge Alerts

```python
# Acknowledge a single alert
client.acknowledge_alert(alert_id="alert-123")

# Acknowledge with note
client.acknowledge_alert(
    alert_id="alert-123",
    acknowledged_by="jane@example.com",
    note="Investigated - seasonal drift, expected",
)
```

### Using CLI

```bash
# List alerts
sentinel alerts list --unacknowledged

# Acknowledge alert
sentinel alerts ack alert-123

# Get alert summary
sentinel alerts summary
```

## Environment Variables

Configure alerts via environment:

```bash
# Slack
export SENTINEL_SLACK_WEBHOOK_URL=https://hooks.slack.com/...

# PagerDuty
export SENTINEL_PAGERDUTY_ROUTING_KEY=your-key

# Email
export SENTINEL_SMTP_HOST=smtp.gmail.com
export SENTINEL_SMTP_PORT=587
export SENTINEL_SMTP_USER=user
export SENTINEL_SMTP_PASSWORD=password
export SENTINEL_ALERT_EMAIL=alerts@example.com
```

## Custom Alert Handlers

Create custom alert handlers:

```python
from sentinel.alerts.base import AlertChannel
from sentinel.core.models import Alert

class CustomChannel(AlertChannel):
    async def send(self, alert: Alert) -> bool:
        # Your custom logic
        print(f"Custom alert: {alert.title}")

        # Call external API, write to database, etc.
        response = await self.http_client.post(
            "https://your-api.com/alerts",
            json=alert.dict(),
        )

        return response.status_code == 200

# Use it
custom = CustomChannel()
client.update_model(model_id=model.id, alert_channels=[custom])
```

## Testing Alerts

Test your alert configuration:

```python
# Send test alert
client.send_test_alert(
    model_id=model.id,
    severity="warning",
    message="Test alert from Sentinel",
)

# Verify in your Slack/PagerDuty/email
```

Using CLI:

```bash
sentinel alerts test --model-id model-123 --severity warning
```

## Best Practices

### 1. Set Appropriate Thresholds

```python
# High-criticality models (fraud, safety)
client.update_model(
    model_id=model.id,
    drift_warning_threshold=0.05,
    drift_critical_threshold=0.1,
)

# Lower-criticality models (recommendations)
client.update_model(
    model_id=model.id,
    drift_warning_threshold=0.15,
    drift_critical_threshold=0.25,
)
```

### 2. Use Severity Wisely

- **Warning**: Investigate when convenient
- **Critical**: Requires immediate attention

### 3. Include Runbook Links

```python
WebhookChannel(
    url="...",
    payload_template={
        "alert": "{{ alert }}",
        "runbook": "https://wiki.example.com/ml-drift-runbook",
    },
)
```

### 4. Route to Right Teams

```python
# Different channels for different model types
if model.name.startswith("fraud-"):
    channels = [pagerduty_fraud_team, slack_fraud_channel]
elif model.name.startswith("recommendation-"):
    channels = [slack_ml_channel]  # No pager for recommendations
```

## Next Steps

- [Prometheus/Grafana](/docs/guides/prometheus-grafana) - Metrics-based alerting
- [Production Deployment](/docs/guides/production-deployment) - Alert best practices
- [Troubleshooting](/docs/troubleshooting/common-issues) - Alert debugging

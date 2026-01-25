---
sidebar_position: 5
title: Alerting Setup
description: Configure alert channels for drift notifications.
---

# Alerting Setup

This guide walks through setting up alerting for drift detection.

## Quick Setup

### Slack

1. Create a Slack webhook:
   - Go to [Slack API](https://api.slack.com/apps)
   - Create app → Incoming Webhooks → Add webhook
   - Copy the webhook URL

2. Configure Sentinel:

```bash
export SENTINEL_SLACK_WEBHOOK_URL=https://hooks.slack.com/services/T00/B00/xxx
sentinel-api
```

3. Enable alerts on your model:

```python
client.update_model(
    model_id=model.id,
    alert_on_warning=True,
    alert_on_critical=True,
)
```

### PagerDuty

1. Get your routing key from PagerDuty service integration

2. Configure:

```bash
export SENTINEL_PAGERDUTY_ROUTING_KEY=your-routing-key
```

3. Enable on model:

```python
client.update_model(
    model_id=model.id,
    alert_on_critical=True,  # PagerDuty for critical only
)
```

## Channel Configuration

### Slack Channel

```python
from sentinel.alerts import SlackChannel

slack = SlackChannel(
    webhook_url="https://hooks.slack.com/services/...",
    channel="#ml-alerts",           # Override webhook default
    username="Sentinel Bot",        # Custom username
    icon_emoji=":robot_face:",      # Custom icon
)

client.update_model(
    model_id=model.id,
    alert_channels=[slack],
)
```

**Message customization:**

```python
slack = SlackChannel(
    webhook_url="...",
    message_template="""
:warning: *{severity}* drift detected

*Model:* {model_name} v{model_version}
*Score:* {drift_score:.4f}
*Status:* {status}

*Drifted Features:*
{feature_list}

<{dashboard_url}|View in Dashboard>
""",
)
```

### PagerDuty Channel

```python
from sentinel.alerts import PagerDutyChannel

pagerduty = PagerDutyChannel(
    routing_key="your-routing-key",
    severity_mapping={
        "warning": "warning",    # Map Sentinel severity to PD severity
        "critical": "critical",
    },
    # Optional: custom event details
    custom_details={
        "service": "ml-platform",
        "team": "data-science",
    },
)
```

### Email Channel

```python
from sentinel.alerts import EmailChannel

email = EmailChannel(
    smtp_host="smtp.gmail.com",
    smtp_port=587,
    smtp_user="your-email@gmail.com",
    smtp_password="app-specific-password",
    from_address="sentinel@yourcompany.com",
    to_addresses=[
        "ml-team@yourcompany.com",
        "oncall@yourcompany.com",
    ],
    use_tls=True,
)
```

**With HTML templates:**

```python
email = EmailChannel(
    ...,
    html_template="""
    <h2>Drift Alert: {model_name}</h2>
    <p><strong>Severity:</strong> {severity}</p>
    <p><strong>Score:</strong> {drift_score:.4f}</p>
    <table>
        <tr><th>Feature</th><th>Score</th></tr>
        {feature_rows}
    </table>
    """,
)
```

### Webhook Channel

For custom integrations:

```python
from sentinel.alerts import WebhookChannel

webhook = WebhookChannel(
    url="https://api.yourservice.com/alerts",
    method="POST",
    headers={
        "Authorization": "Bearer token",
        "Content-Type": "application/json",
    },
    # Custom payload template
    payload_template={
        "type": "ml_drift_alert",
        "model": "{model_name}",
        "severity": "{severity}",
        "score": "{drift_score}",
        "timestamp": "{timestamp}",
        "details": {
            "features": "{drifted_features}",
        },
    },
)
```

## Multiple Channels

Configure different channels for different scenarios:

```python
from sentinel.alerts import SlackChannel, PagerDutyChannel, EmailChannel

# Slack for all alerts
slack = SlackChannel(webhook_url="...")

# PagerDuty for critical only
pagerduty = PagerDutyChannel(routing_key="...")

# Email as backup
email = EmailChannel(...)

# Configure based on model criticality
# High-criticality model
client.update_model(
    model_id=fraud_model.id,
    alert_on_warning=True,
    alert_on_critical=True,
    alert_channels=[slack, pagerduty, email],
)

# Lower-criticality model
client.update_model(
    model_id=recommendation_model.id,
    alert_on_warning=False,      # No warning alerts
    alert_on_critical=True,
    alert_channels=[slack],      # Slack only
)
```

## Alert Rules

### Thresholds

Configure when alerts trigger:

```python
client.update_model(
    model_id=model.id,
    # Custom thresholds
    drift_warning_threshold=0.15,   # Default: 0.1
    drift_critical_threshold=0.25,  # Default: 0.2

    # What to alert on
    alert_on_warning=True,
    alert_on_critical=True,
)
```

### Cooldown Period

Prevent alert spam:

```python
client.update_model(
    model_id=model.id,
    alert_cooldown_minutes=60,  # Min time between same alerts
)
```

### Feature-specific Alerts

Alert only on specific features:

```python
client.update_model(
    model_id=model.id,
    alert_features=["transaction_amount", "user_segment"],  # Only these
    # Or exclude features
    ignore_features=["timestamp", "hour_of_day"],
)
```

## Testing Alerts

### Send Test Alert

```python
# Send test alert to verify configuration
client.send_test_alert(
    model_id=model.id,
    severity="warning",
    message="Test alert from Sentinel setup",
)
```

### Using CLI

```bash
# Test all configured channels
sentinel alerts test --model-id model-123

# Test specific severity
sentinel alerts test --model-id model-123 --severity critical
```

### Verify Channel

```python
from sentinel.alerts import SlackChannel

slack = SlackChannel(webhook_url="...")

# Test connection
result = await slack.test_connection()
if result.success:
    print("Slack connection OK")
else:
    print(f"Slack error: {result.error}")
```

## Managing Alerts

### List Alerts

```python
# All unacknowledged
alerts = client.list_alerts(acknowledged=False)

# For specific model
alerts = client.list_alerts(model_id=model.id)

# By severity
alerts = client.list_alerts(severity="critical")
```

### Acknowledge

```python
# Single alert
client.acknowledge_alert(
    alert_id="alert-123",
    acknowledged_by="jane@example.com",
    note="Investigated - seasonal drift, expected",
)

# Bulk acknowledge
for alert in alerts:
    client.acknowledge_alert(alert.id)
```

### Using CLI

```bash
# List alerts
sentinel alerts list
sentinel alerts list --unacknowledged
sentinel alerts list --severity critical

# Acknowledge
sentinel alerts ack alert-123
sentinel alerts ack alert-123 --note "Expected seasonal drift"

# Summary
sentinel alerts summary
```

## Environment Variables

Configure alerts via environment:

```bash
# Slack
export SENTINEL_SLACK_WEBHOOK_URL=https://hooks.slack.com/...
export SENTINEL_SLACK_CHANNEL=#ml-alerts

# PagerDuty
export SENTINEL_PAGERDUTY_ROUTING_KEY=your-key

# Email
export SENTINEL_SMTP_HOST=smtp.gmail.com
export SENTINEL_SMTP_PORT=587
export SENTINEL_SMTP_USER=user@gmail.com
export SENTINEL_SMTP_PASSWORD=app-password
export SENTINEL_ALERT_EMAILS=team@example.com,oncall@example.com

# General
export SENTINEL_ALERT_COOLDOWN_MINUTES=60
```

## Custom Alert Handlers

Create your own alert channel:

```python
from sentinel.alerts.base import AlertChannel
from sentinel.core.models import Alert
import httpx

class TeamsChannel(AlertChannel):
    """Microsoft Teams alert channel."""

    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url

    async def send(self, alert: Alert) -> bool:
        payload = {
            "@type": "MessageCard",
            "themeColor": "FF0000" if alert.severity == "critical" else "FFA500",
            "summary": alert.title,
            "sections": [{
                "activityTitle": alert.title,
                "facts": [
                    {"name": "Model", "value": alert.model_id},
                    {"name": "Severity", "value": alert.severity},
                    {"name": "Score", "value": f"{alert.drift_score:.4f}"},
                ],
                "markdown": True,
            }],
        }

        async with httpx.AsyncClient() as client:
            response = await client.post(self.webhook_url, json=payload)
            return response.status_code == 200

    async def test_connection(self) -> bool:
        # Send a test message
        return await self.send(Alert(
            title="Test Alert",
            severity="info",
            message="Testing Teams connection",
        ))

# Use it
teams = TeamsChannel(webhook_url="https://outlook.office.com/webhook/...")
client.update_model(model_id=model.id, alert_channels=[teams])
```

## Best Practices

### 1. Route by Severity

```python
# Critical → PagerDuty + Slack
# Warning → Slack only
# Info → Log only (no alert)

if model.is_business_critical:
    channels = [pagerduty, slack, email]
    alert_on_warning = True
else:
    channels = [slack]
    alert_on_warning = False
```

### 2. Include Runbook Links

```python
slack = SlackChannel(
    webhook_url="...",
    message_template="""
*{severity}* drift on {model_name}

:book: <https://wiki.example.com/runbooks/ml-drift|Runbook>
:chart_with_upwards_trend: <{dashboard_url}|Dashboard>
""",
)
```

### 3. Set Appropriate Cooldowns

```python
# High-frequency models: longer cooldown
client.update_model(model_id=high_freq_model.id, alert_cooldown_minutes=120)

# Low-frequency models: shorter cooldown
client.update_model(model_id=low_freq_model.id, alert_cooldown_minutes=30)
```

### 4. Test Regularly

```bash
# Add to your CI/CD or cron
sentinel alerts test --model-id production-model --severity warning
```

## Next Steps

- [Prometheus/Grafana](/docs/guides/prometheus-grafana) - Metrics-based alerts
- [Production Deployment](/docs/guides/production-deployment) - Full setup
- [Troubleshooting](/docs/troubleshooting/common-issues) - Debug alerts

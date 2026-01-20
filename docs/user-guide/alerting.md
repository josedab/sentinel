# Alerting

Sentinel supports multiple alert channels to notify you when drift is detected.

## Supported Channels

- **Slack** - Webhook-based notifications
- **Email** - SMTP-based email alerts
- **PagerDuty** - Incident management integration
- **Webhooks** - Generic HTTP webhooks for custom integrations

## Alert Flow

```
Drift Detected → Alert Manager → Deduplication → Rate Limiting → Channels
```

The Alert Manager:

1. Creates alerts from drift reports
2. Deduplicates alerts within a time window
3. Applies rate limiting to prevent alert fatigue
4. Routes to configured channels

## Slack Integration

### Setup

1. Create a Slack Incoming Webhook in your workspace
2. Configure the channel in Sentinel

```python
from sentinel.alerts.slack import SlackChannel
from sentinel.alerts.manager import AlertManager

slack = SlackChannel(
    webhook_url="https://hooks.slack.com/services/T00/B00/XXXX",
    channel="#ml-alerts",  # Optional: override default channel
    username="Sentinel Bot",
    icon_emoji=":chart_with_upwards_trend:",
)

# Register with alert manager
alert_manager.register_channel("slack", slack)
```

### Environment Variables

```bash
export SENTINEL_SLACK_WEBHOOK_URL=https://hooks.slack.com/services/...
```

## Email Integration

### Setup

```python
from sentinel.alerts.email import EmailChannel

email = EmailChannel(
    smtp_host="smtp.gmail.com",
    smtp_port=587,
    username="alerts@yourcompany.com",
    password="app-password",
    from_email="sentinel@yourcompany.com",
    to_emails=[
        "ml-team@yourcompany.com",
        "oncall@yourcompany.com",
    ],
    use_tls=True,
)

alert_manager.register_channel("email", email)
```

### Environment Variables

```bash
export SENTINEL_SMTP_HOST=smtp.gmail.com
export SENTINEL_SMTP_PORT=587
export SENTINEL_SMTP_USERNAME=alerts@yourcompany.com
export SENTINEL_SMTP_PASSWORD=your-app-password
export SENTINEL_ALERT_EMAILS=team@example.com,oncall@example.com
```

## Webhook Integration

For custom integrations with your own services:

```python
from sentinel.alerts.webhook import WebhookChannel

webhook = WebhookChannel(
    url="https://your-service.com/api/alerts",
    headers={
        "Authorization": "Bearer your-token",
        "Content-Type": "application/json",
    },
    timeout=10.0,
    include_metadata=True,
)

alert_manager.register_channel("custom", webhook)
```

### Webhook Payload Format

```json
{
  "event_type": "sentinel.drift.alert",
  "alert": {
    "id": "alert-uuid",
    "model_id": "model-uuid",
    "severity": "warning",
    "title": "Drift Detected: my-model (Warning)",
    "message": "Drift detected in model...",
    "timestamp": "2024-01-15T10:30:00Z",
    "drift_report_id": "report-uuid",
    "acknowledged": false,
    "metadata": {
      "overall_score": 0.15,
      "n_drifted_features": 2,
      "drifted_features": ["age", "income"]
    }
  }
}
```

## Per-Model Alert Configuration

Configure which channels receive alerts for specific models:

```python
# During model registration
model = client.register_model(
    name="critical-model",
    features=[...],
    alert_on_warning=True,
    alert_on_critical=True,
    alert_channels=["slack", "email", "pagerduty"],
)

# Or via the alert manager
alert_manager.set_model_channels(
    model_id=model.id,
    channel_names=["slack", "email"],
)
```

## Alert Deduplication

Prevent alert fatigue with deduplication:

```python
alert_manager = AlertManager(
    storage=storage,
    deduplication_window_minutes=60,  # Suppress duplicates for 1 hour
    max_alerts_per_hour=10,           # Rate limit per model
)
```

## Alert Acknowledgment

Acknowledge alerts via the API or SDK:

```python
# Via SDK
client.acknowledge_alert(
    alert_id="alert-uuid",
    acknowledged_by="operator@example.com",
)
```

```bash
# Via API
curl -X POST http://localhost:8000/alerts/{alert_id}/acknowledge \
  -H "Content-Type: application/json" \
  -d '{"acknowledged_by": "operator@example.com"}'
```

## Testing Channels

Verify your channel configuration:

```python
# Test all channels
results = await alert_manager.test_all_channels()
print(results)  # {"slack": True, "email": True, ...}

# Test specific channel
success = await slack_channel.test_connection()
```

## Best Practices

1. **Start with Warning alerts** - Don't alert on every minor drift
2. **Use appropriate channels** - Critical alerts to PagerDuty, warnings to Slack
3. **Set reasonable deduplication** - 30-60 minutes is usually good
4. **Include runbooks** - Link to documentation in alert messages
5. **Test your channels** - Verify delivery before relying on them

## Next Steps

- [Dashboard Guide](dashboard.md) - Visualize alerts and drift
- [API Reference](../api-reference/rest-api.md) - Alert management endpoints

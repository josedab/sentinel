---
sidebar_position: 2
title: Debugging
description: Debug Sentinel issues with logging and diagnostics.
---

# Debugging

Tools and techniques for debugging Sentinel issues.

## Enable Debug Logging

### Environment Variable

```bash
export SENTINEL_LOG_LEVEL=DEBUG
export SENTINEL_DEBUG=true
sentinel-api
```

### Python Logging

```python
import logging

# Enable all Sentinel logs
logging.getLogger("sentinel").setLevel(logging.DEBUG)

# Enable HTTP request logging
logging.getLogger("httpx").setLevel(logging.DEBUG)

# Format with timestamps
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
```

## CLI Diagnostics

### Health Check

```bash
sentinel doctor
```

Output:
```
Sentinel Health Check
=====================
API URL: http://localhost:8000
✓ API is reachable
✓ Authentication successful
✓ Database connected
✓ Metrics endpoint available

All checks passed!
```

### Verbose Mode

```bash
sentinel --verbose models list
```

Shows detailed request/response information.

## API Diagnostics

### Health Endpoint

```bash
curl http://localhost:8000/health
```

```json
{
  "status": "healthy",
  "version": "0.1.0"
}
```

### Readiness Endpoint

```bash
curl http://localhost:8000/ready
```

```json
{
  "status": "ready",
  "components": {
    "database": "connected",
    "metrics": "enabled"
  }
}
```

## SDK Debugging

### Request Logging

```python
from sentinel.sdk import SentinelClient
import httpx

# Create client with logging
client = SentinelClient(
    base_url="http://localhost:8000",
    http_client=httpx.Client(
        event_hooks={
            "request": [lambda r: print(f"Request: {r.method} {r.url}")],
            "response": [lambda r: print(f"Response: {r.status_code}")],
        }
    ),
)
```

### Error Details

```python
from sentinel.exceptions import SentinelError

try:
    status = client.get_drift_status("invalid-id")
except SentinelError as e:
    print(f"Error type: {type(e).__name__}")
    print(f"Message: {e}")
    if hasattr(e, "status_code"):
        print(f"Status code: {e.status_code}")
    if hasattr(e, "response_body"):
        print(f"Response: {e.response_body}")
```

## Database Debugging

### SQLite

```bash
# Open database
sqlite3 sentinel.db

# Check tables
.tables

# Query predictions
SELECT COUNT(*) FROM predictions;
SELECT * FROM predictions ORDER BY created_at DESC LIMIT 5;

# Check drift reports
SELECT * FROM drift_reports ORDER BY created_at DESC LIMIT 5;

# Database integrity
PRAGMA integrity_check;
```

### PostgreSQL

```bash
# Connect
psql -U sentinel_user -d sentinel

# Check tables
\dt

# Table sizes
SELECT relname, pg_size_pretty(pg_total_relation_size(relid))
FROM pg_catalog.pg_statio_user_tables
ORDER BY pg_total_relation_size(relid) DESC;

# Active connections
SELECT * FROM pg_stat_activity WHERE datname = 'sentinel';

# Slow queries
SELECT query, calls, mean_time
FROM pg_stat_statements
ORDER BY mean_time DESC
LIMIT 10;
```

## Drift Detection Debugging

### Inspect Reference Data

```python
ref_data = client.get_reference_data(model_id)
print(f"Samples: {ref_data.n_samples}")
print(f"Created: {ref_data.created_at}")

for feature, stats in ref_data.feature_statistics.items():
    print(f"\n{feature}:")
    for key, value in stats.items():
        print(f"  {key}: {value}")
```

### Inspect Current Data

```python
predictions = client.get_predictions(model_id, limit=1000)
print(f"Total predictions: {predictions.total}")

# Analyze a feature
import statistics
feature_values = [p.features["amount"] for p in predictions.items]
print(f"Current mean: {statistics.mean(feature_values):.2f}")
print(f"Current std: {statistics.stdev(feature_values):.2f}")
```

### Manual Drift Check

```python
from sentinel.drift import KSTestDetector
import numpy as np

detector = KSTestDetector()

reference_data = np.array([...])  # From reference
current_data = np.array([...])    # From predictions

result = detector.detect(reference_data, current_data, "feature_name")
print(f"Score: {result.drift_score}")
print(f"P-value: {result.p_value}")
print(f"Detected: {result.drift_detected}")
```

## Alert Debugging

### Test Alert Channels

```python
from sentinel.alerts import SlackChannel

slack = SlackChannel(webhook_url="...")

# Test connection
result = await slack.test_connection()
print(f"Success: {result.success}")
print(f"Error: {result.error}")

# Send test message
from sentinel.core.models import Alert

test_alert = Alert(
    model_id="test",
    severity="info",
    title="Test Alert",
    message="Testing alert delivery",
)
sent = await slack.send(test_alert)
print(f"Sent: {sent}")
```

### Check Alert History

```python
alerts = client.list_alerts(model_id=model_id)
for alert in alerts:
    print(f"{alert.created_at}: [{alert.severity}] {alert.title}")
    print(f"  Acknowledged: {alert.acknowledged}")
    if alert.acknowledged:
        print(f"  By: {alert.acknowledged_by} at {alert.acknowledged_at}")
```

## Metrics Debugging

### Check Prometheus Metrics

```bash
# Get all Sentinel metrics
curl http://localhost:8000/metrics | grep sentinel_

# Specific metric
curl http://localhost:8000/metrics | grep sentinel_drift_score
```

### Verify Collector

```python
from sentinel.metrics.collectors import MetricsCollector

collector = MetricsCollector(storage=storage)
await collector.collect()

# Check registry
from prometheus_client import REGISTRY
for metric in REGISTRY.collect():
    if metric.name.startswith("sentinel"):
        print(f"{metric.name}: {metric.samples}")
```

## Common Debug Scenarios

### "Why is drift always warning?"

```python
# Check thresholds
model = client.get_model(model_id)
print(f"Warning threshold: {model.drift_warning_threshold}")
print(f"Critical threshold: {model.drift_critical_threshold}")

# Check actual scores
status = client.get_drift_status(model_id)
print(f"Overall score: {status['overall_score']}")

# If score is between thresholds, that's why it's warning
```

### "Why are predictions not being logged?"

```python
# Enable request logging
import logging
logging.getLogger("httpx").setLevel(logging.DEBUG)

# Try logging a prediction
try:
    result = client.log_prediction(
        model_id=model_id,
        features={"amount": 100},
        prediction=1,
    )
    print(f"Success: {result}")
except Exception as e:
    print(f"Error: {type(e).__name__}: {e}")
```

### "Why is the API slow?"

```bash
# Check API metrics
curl http://localhost:8000/metrics | grep sentinel_api_request_duration

# Profile database
export SENTINEL_LOG_LEVEL=DEBUG
# Look for slow queries in logs
```

## Getting Help

If you can't resolve an issue:

1. **Check logs** with DEBUG level
2. **Run doctor** command
3. **Capture reproduction steps**
4. **File issue** at https://github.com/sentinel-ml/sentinel/issues

---
sidebar_position: 1
title: Common Issues
description: Solutions to common problems with Sentinel.
---

# Common Issues

Solutions to frequently encountered problems.

## Connection Issues

### Cannot Connect to API

**Symptom:** `ConnectionError: Failed to connect to http://localhost:8000`

**Solutions:**

1. **Verify API is running:**
   ```bash
   curl http://localhost:8000/health
   ```

2. **Check the URL:**
   ```python
   # Correct
   client = SentinelClient("http://localhost:8000")

   # Wrong - no protocol
   client = SentinelClient("localhost:8000")
   ```

3. **Check firewall/network:**
   ```bash
   # Test connectivity
   telnet localhost 8000
   ```

4. **Verify port is not in use:**
   ```bash
   lsof -i :8000
   ```

### API Key Authentication Fails

**Symptom:** `401 Unauthorized`

**Solutions:**

1. **Check API key is set:**
   ```python
   client = SentinelClient(
       base_url="http://localhost:8000",
       api_key="your-api-key",  # Must match server config
   )
   ```

2. **Verify server has same key:**
   ```bash
   # Server side
   export SENTINEL_API_KEY=your-api-key
   ```

3. **Check header name:**
   ```bash
   curl -H "X-API-Key: your-key" http://localhost:8000/models
   ```

## Drift Detection Issues

### Drift Status Shows "Unknown"

**Symptom:** `get_drift_status()` returns `unknown` status

**Causes:**

1. **No reference data:**
   ```python
   # Set reference data first
   client.set_reference_data(
       model_id=model.id,
       feature_statistics={...},
       n_samples=1000,
   )
   ```

2. **Insufficient samples:**
   ```python
   # Check prediction count
   predictions = client.get_predictions(model_id, limit=1)
   print(f"Total predictions: {predictions.total}")
   # Need at least 100 (default min_samples)
   ```

3. **No recent predictions:**
   ```python
   # Log more predictions
   for _ in range(100):
       client.log_prediction(model_id, features, prediction)
   ```

### "Reference Data Not Found" Error

**Symptom:** `ReferenceDataNotFoundError`

**Solution:**

```python
# Set reference data before checking drift
client.set_reference_data(
    model_id=model.id,
    feature_statistics={
        "amount": {"mean": 100, "std": 50},
    },
    n_samples=1000,
)

# Now check drift
status = client.get_drift_status(model.id)
```

### Drift Score Always 0

**Symptom:** All features show drift_score = 0

**Causes:**

1. **Identical data:** Production data matches reference exactly
2. **Single value:** Feature has no variance
3. **Missing values:** Feature data is null

**Debug:**

```python
# Compare distributions
ref_data = client.get_reference_data(model.id)
predictions = client.get_predictions(model.id, limit=1000)

# Check variance
import statistics
feature_values = [p.features["amount"] for p in predictions]
print(f"Mean: {statistics.mean(feature_values)}")
print(f"Std: {statistics.stdev(feature_values)}")
```

## Alert Issues

### Alerts Not Being Sent

**Symptom:** Drift is detected but no alerts received

**Solutions:**

1. **Check alert configuration:**
   ```python
   model = client.get_model(model_id)
   print(f"Alert on warning: {model.alert_on_warning}")
   print(f"Alert on critical: {model.alert_on_critical}")
   ```

2. **Enable alerts:**
   ```python
   client.update_model(
       model_id=model.id,
       alert_on_warning=True,
       alert_on_critical=True,
   )
   ```

3. **Check alert channels:**
   ```bash
   # Verify Slack webhook
   curl -X POST https://hooks.slack.com/services/... \
     -d '{"text":"Test message"}'
   ```

4. **Check cooldown:**
   ```python
   # Alerts may be in cooldown period
   alerts = client.list_alerts(model_id=model.id)
   for alert in alerts:
       print(f"{alert.created_at}: {alert.title}")
   ```

### Slack Webhook Not Working

**Symptom:** No messages in Slack

**Debug:**

```python
from sentinel.alerts import SlackChannel

slack = SlackChannel(webhook_url="https://hooks.slack.com/...")
result = await slack.test_connection()
if not result.success:
    print(f"Error: {result.error}")
```

**Common issues:**
- Webhook URL expired or revoked
- Channel no longer exists
- Bot removed from channel

## Performance Issues

### Slow API Responses

**Symptom:** API requests taking more than 1 second

**Solutions:**

1. **Check database:**
   ```bash
   # For SQLite, enable WAL mode
   export SENTINEL_STORAGE_SQLITE_WAL_MODE=true
   ```

2. **Add indexes (PostgreSQL):**
   ```sql
   CREATE INDEX idx_predictions_model_time
   ON predictions(model_id, created_at DESC);
   ```

3. **Increase workers:**
   ```bash
   export SENTINEL_API_WORKERS=4
   ```

### High Memory Usage

**Symptom:** Sentinel using excessive memory

**Solutions:**

1. **Enable data retention:**
   ```python
   # Delete old predictions
   from datetime import timedelta
   cutoff = datetime.utcnow() - timedelta(days=30)
   await storage.delete_predictions(before=cutoff)
   ```

2. **Use batch logging:**
   ```python
   # More memory efficient
   client.log_predictions_batch(model_id, predictions)
   ```

### Database Locked (SQLite)

**Symptom:** `database is locked` error

**Solutions:**

1. **Enable WAL mode:**
   ```bash
   export SENTINEL_STORAGE_SQLITE_WAL_MODE=true
   ```

2. **Increase timeout:**
   ```bash
   export SENTINEL_STORAGE_SQLITE_TIMEOUT=30
   ```

3. **Reduce concurrent access:**
   - Use single API worker
   - Or switch to PostgreSQL

## CLI Issues

### "Command not found: sentinel"

**Solution:**

```bash
# Ensure CLI extras installed
pip install sentinel-ml[cli]

# Or check PATH
python -m sentinel.cli --help
```

### CLI Can't Connect

**Solution:**

```bash
# Initialize config
sentinel init --api-url http://localhost:8000

# Verify with doctor
sentinel doctor
```

## Model Issues

### "Model not found"

**Symptom:** `ModelNotFoundError`

**Solutions:**

```python
# List available models
models = client.list_models()
for m in models:
    print(f"{m.id}: {m.name}")

# Check if ID is correct
model = client.get_model("correct-model-id")
```

### Feature Mismatch

**Symptom:** Prediction logging fails with feature validation error

**Solution:**

```python
# Check model's expected features
model = client.get_model(model_id)
expected = {f.name for f in model.features}
print(f"Expected features: {expected}")

# Ensure prediction has all features
prediction_features = {"age": 35, "income": 50000}
missing = expected - set(prediction_features.keys())
if missing:
    print(f"Missing features: {missing}")
```

## Metrics Issues

### /metrics Returns 404

**Solution:**

```bash
# Enable metrics
export SENTINEL_METRICS_ENABLED=true

# Install metrics dependency
pip install sentinel-ml[metrics]
```

### Metrics Not Updating

**Symptom:** Prometheus metrics show stale values

**Check collection interval:**

```bash
export SENTINEL_METRICS_COLLECT_INTERVAL=30  # seconds
```

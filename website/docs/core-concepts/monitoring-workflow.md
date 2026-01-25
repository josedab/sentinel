---
sidebar_position: 4
title: Monitoring Workflow
description: End-to-end workflow for monitoring ML models with Sentinel.
---

# Monitoring Workflow

This guide walks through the complete workflow for monitoring an ML model in production.

## Overview

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  1. Train   │────▶│ 2. Register │────▶│ 3. Deploy   │────▶│ 4. Monitor  │
│   Model     │     │  & Set Ref  │     │  & Log      │     │  & Alert    │
└─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
                           │                   │                   │
                           ▼                   ▼                   ▼
                    ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
                    │  Sentinel   │     │   Python    │     │  Dashboard  │
                    │   Storage   │     │    SDK      │     │  & Alerts   │
                    └─────────────┘     └─────────────┘     └─────────────┘
```

## Step 1: Train Your Model

Train your model using your preferred framework:

```python
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
import pandas as pd

# Load and prepare data
df = pd.read_csv("data.csv")
X = df[["age", "income", "tenure"]]
y = df["target"]

X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2)

# Train model
model = RandomForestClassifier()
model.fit(X_train, y_train)

# Save for deployment
import joblib
joblib.dump(model, "model.pkl")
```

## Step 2: Register Model & Set Reference

Register your model with Sentinel and set reference data:

```python
from sentinel.sdk import SentinelClient
from sentinel.core.models import Feature
from sentinel.core.types import DataType

# Connect to Sentinel
client = SentinelClient("http://localhost:8000")

# Register the model
sentinel_model = client.register_model(
    name="customer-churn-predictor",
    version="1.0.0",
    features=[
        Feature(name="age", data_type=DataType.NUMERIC),
        Feature(name="income", data_type=DataType.NUMERIC),
        Feature(name="tenure", data_type=DataType.NUMERIC),
    ],
    prediction_type="classification",
)

# Compute reference statistics from training data
reference_stats = {
    "age": {
        "mean": X_train["age"].mean(),
        "std": X_train["age"].std(),
        "min": X_train["age"].min(),
        "max": X_train["age"].max(),
    },
    "income": {
        "mean": X_train["income"].mean(),
        "std": X_train["income"].std(),
        "min": X_train["income"].min(),
        "max": X_train["income"].max(),
    },
    "tenure": {
        "mean": X_train["tenure"].mean(),
        "std": X_train["tenure"].std(),
        "min": X_train["tenure"].min(),
        "max": X_train["tenure"].max(),
    },
}

# Set reference data
client.set_reference_data(
    model_id=sentinel_model.id,
    feature_statistics=reference_stats,
    n_samples=len(X_train),
)

print(f"Model ID: {sentinel_model.id}")  # Save this!
```

## Step 3: Deploy & Log Predictions

Integrate Sentinel into your prediction pipeline:

### Option A: Manual Logging

```python
# In your prediction service
import joblib
from sentinel.sdk import SentinelClient

model = joblib.load("model.pkl")
sentinel = SentinelClient("http://localhost:8000")
MODEL_ID = "your-model-id"

def predict(features: dict) -> dict:
    # Make prediction
    X = [[features["age"], features["income"], features["tenure"]]]
    prediction = model.predict(X)[0]
    probabilities = model.predict_proba(X)[0].tolist()

    # Log to Sentinel
    sentinel.log_prediction(
        model_id=MODEL_ID,
        features=features,
        prediction=int(prediction),
        prediction_proba=probabilities,
    )

    return {
        "prediction": int(prediction),
        "probability": probabilities[1],
    }
```

### Option B: Using Decorator

```python
from sentinel.sdk import SentinelClient, monitor_prediction, set_global_client

client = SentinelClient("http://localhost:8000")
set_global_client(client)

@monitor_prediction(model_id="your-model-id")
def predict(features: dict) -> int:
    X = [[features["age"], features["income"], features["tenure"]]]
    return model.predict(X)[0]
```

### Option C: Batch Logging

For high-throughput systems:

```python
from sentinel.sdk import SentinelClient

client = SentinelClient("http://localhost:8000")

# Collect predictions
batch = []

for request in requests:
    prediction = model.predict([request.features])[0]
    batch.append({
        "features": request.features,
        "prediction": int(prediction),
    })

    # Flush periodically
    if len(batch) >= 100:
        client.log_predictions_batch(model_id=MODEL_ID, predictions=batch)
        batch = []

# Final flush
if batch:
    client.log_predictions_batch(model_id=MODEL_ID, predictions=batch)
```

## Step 4: Monitor & Alert

### Automatic Monitoring

Sentinel automatically runs drift checks on a schedule. Configure it:

```python
# Set monitoring interval (default: every 5 minutes)
client.update_model(
    model_id=MODEL_ID,
    monitoring_interval_seconds=300,
)
```

### Manual Drift Check

Trigger drift analysis on demand:

```python
# Check current status
status = client.get_drift_status(MODEL_ID)
print(f"Overall Status: {status['status']}")
print(f"Score: {status['overall_score']:.4f}")

# Trigger detailed check
report = client.trigger_drift_check(MODEL_ID)

print("\nFeature-level drift:")
for feature in report.feature_results:
    print(f"  {feature.feature_name}: {feature.drift_score:.4f} ({feature.status})")
```

### Configure Alerts

Set up alert notifications:

```python
from sentinel.alerts import SlackChannel

# Configure Slack alerts
client.update_model(
    model_id=MODEL_ID,
    alert_on_warning=True,
    alert_on_critical=True,
    alert_channels=[
        SlackChannel(
            webhook_url="https://hooks.slack.com/services/xxx",
            channel="#ml-alerts",
        ),
    ],
)
```

### View in Dashboard

Open the dashboard to visualize drift:

```bash
sentinel-dashboard
# Opens http://localhost:8501
```

## Step 5: Respond to Drift

When drift is detected:

### 1. Investigate

```python
# Get drift history
history = client.get_drift_history(MODEL_ID, limit=10)

for report in history:
    print(f"{report.timestamp}: {report.overall_status}")
    for feature in report.feature_results:
        if feature.drift_detected:
            print(f"  - {feature.feature_name} drifted: {feature.drift_score:.4f}")
```

### 2. Analyze Root Cause

```python
# Compare distributions
import matplotlib.pyplot as plt

# Get recent predictions
predictions = client.get_predictions(MODEL_ID, limit=1000)

# Extract feature values
ages = [p.features["age"] for p in predictions]

# Compare to reference
ref_data = client.get_reference_data(MODEL_ID)
ref_mean = ref_data.feature_statistics["age"]["mean"]
ref_std = ref_data.feature_statistics["age"]["std"]

print(f"Reference: mean={ref_mean:.1f}, std={ref_std:.1f}")
print(f"Current: mean={sum(ages)/len(ages):.1f}, std={pd.Series(ages).std():.1f}")
```

### 3. Take Action

Options when significant drift is detected:

1. **Retrain**: Update model with recent data
2. **Update reference**: If drift is expected (seasonality)
3. **Investigate upstream**: Check data pipeline for issues
4. **Acknowledge**: If drift is acceptable, silence alerts

```python
# Option 1: Retrain and update reference
model.fit(X_new, y_new)
client.set_reference_data(MODEL_ID, new_stats, len(X_new))

# Option 2: Update reference only
client.set_reference_data(MODEL_ID, current_period_stats, n_samples)

# Option 3: Acknowledge alerts
alerts = client.list_alerts(MODEL_ID, acknowledged=False)
for alert in alerts:
    client.acknowledge_alert(alert.id)
```

## Complete Example

```python
"""Complete Sentinel monitoring workflow."""

from sentinel.sdk import SentinelClient, monitor_prediction, set_global_client
from sentinel.core.models import Feature
from sentinel.core.types import DataType
from sklearn.ensemble import RandomForestClassifier
import pandas as pd

# 1. Setup
client = SentinelClient("http://localhost:8000")
set_global_client(client)

# 2. Train model
df = pd.read_csv("data.csv")
X = df[["age", "income", "tenure"]]
y = df["target"]
ml_model = RandomForestClassifier().fit(X, y)

# 3. Register with Sentinel
sentinel_model = client.register_model(
    name="churn-predictor",
    version="1.0.0",
    features=[
        Feature(name="age", data_type=DataType.NUMERIC),
        Feature(name="income", data_type=DataType.NUMERIC),
        Feature(name="tenure", data_type=DataType.NUMERIC),
    ],
)

# 4. Set reference
client.set_reference_data(
    model_id=sentinel_model.id,
    feature_statistics={
        "age": {"mean": X["age"].mean(), "std": X["age"].std()},
        "income": {"mean": X["income"].mean(), "std": X["income"].std()},
        "tenure": {"mean": X["tenure"].mean(), "std": X["tenure"].std()},
    },
    n_samples=len(X),
)

# 5. Deploy with monitoring
@monitor_prediction(model_id=sentinel_model.id)
def predict(features: dict) -> int:
    X_pred = [[features["age"], features["income"], features["tenure"]]]
    return int(ml_model.predict(X_pred)[0])

# 6. Check drift periodically
status = client.get_drift_status(sentinel_model.id)
if status["status"] == "critical":
    print("Critical drift detected! Investigation needed.")
```

## Next Steps

- [Alerting](/docs/core-concepts/alerting) - Configure alert channels
- [Prometheus Integration](/docs/guides/prometheus-grafana) - Set up metrics
- [Production Deployment](/docs/guides/production-deployment) - Best practices

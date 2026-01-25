---
sidebar_position: 3
title: MLflow Integration
description: Integrate Sentinel with MLflow for seamless model registry and monitoring.
---

# MLflow Integration

Sentinel provides native integration with MLflow for automatic model registration, prediction tracking, and drift metrics logging.

## Installation

```bash
pip install sentinel-ml[mlflow]
```

## Quick Start

```python
from sentinel.integrations.mlflow import MLflowIntegration
from sentinel.sdk import SentinelClient

# Initialize clients
sentinel = SentinelClient("http://localhost:8000")
integration = MLflowIntegration(
    mlflow_tracking_uri="http://localhost:5000",
    sentinel_client=sentinel,
)

# Sync models from MLflow registry
synced = integration.sync_models(stage="Production")
print(f"Synced {len(synced)} models")
```

## Sync Models from Registry

Automatically register MLflow models in Sentinel:

```python
from sentinel.integrations.mlflow import MLflowIntegration

integration = MLflowIntegration(
    mlflow_tracking_uri="http://localhost:5000",
    sentinel_client=sentinel,
)

# Sync all production models
synced_models = integration.sync_models(stage="Production")

for mlflow_name, sentinel_model in synced_models.items():
    print(f"MLflow '{mlflow_name}' → Sentinel '{sentinel_model.id}'")

# Sync specific models
synced = integration.sync_models(
    stage="Production",
    model_names=["fraud-detector", "churn-predictor"],
)

# Sync with custom mapping
synced = integration.sync_models(
    stage="Production",
    name_mapping={
        "ml-fraud-v2": "fraud-detector",  # MLflow name → Sentinel name
    },
)
```

## Automatic Feature Inference

MLflow model signatures are used to infer Sentinel features:

```python
# If your MLflow model has a signature like:
# inputs:
#   - name: age, type: double
#   - name: income, type: double
#   - name: category, type: string

# Sentinel will automatically create:
# - Feature(name="age", data_type=DataType.NUMERIC)
# - Feature(name="income", data_type=DataType.NUMERIC)
# - Feature(name="category", data_type=DataType.CATEGORICAL)
```

Override inferred types if needed:

```python
synced = integration.sync_models(
    stage="Production",
    feature_overrides={
        "my-model": {
            "encoded_category": DataType.NUMERIC,  # Override inferred type
        }
    },
)
```

## Monitor MLflow Model Predictions

### Using MLflowModelMonitor

```python
from sentinel.integrations.mlflow import MLflowModelMonitor

# Create monitor for deployed model
monitor = MLflowModelMonitor(
    model_uri="models:/fraud-detector/Production",
    sentinel_client=sentinel,
    sentinel_model_id=sentinel_model.id,
)

# Make monitored predictions
result = monitor.predict({"age": 35, "income": 65000})
# Prediction is automatically logged to Sentinel
```

### Using load_monitored_model

```python
from sentinel.integrations.mlflow import load_monitored_model

# Load model with automatic monitoring
model = load_monitored_model(
    model_uri="models:/fraud-detector/Production",
    sentinel_client=sentinel,
    sample_rate=0.1,  # Log 10% of predictions
)

# Use like normal MLflow model
predictions = model.predict(X_test)
# 10% of predictions automatically logged
```

## Training Callback

Use the callback during training to automatically set reference data:

```python
import mlflow
from sentinel.integrations.mlflow import SentinelMLflowCallback

# Create callback
callback = SentinelMLflowCallback(
    sentinel_client=sentinel,
    model_name="my-classifier",
    version="1.0.0",
)

# During training
with mlflow.start_run():
    # Train your model
    model.fit(X_train, y_train)

    # Log model to MLflow
    mlflow.sklearn.log_model(model, "model")

    # Set reference data in Sentinel
    callback.on_training_end(X_train, y_train, model)
```

The callback:
1. Registers the model in Sentinel (if not exists)
2. Computes reference statistics from training data
3. Sets the reference data

## Log Drift to MLflow

Log drift metrics back to MLflow experiments:

```python
from sentinel.integrations.mlflow import log_drift_to_mlflow

# Get drift report from Sentinel
report = sentinel.trigger_drift_check(model_id)

# Log to MLflow
with mlflow.start_run(run_id=deployment_run_id):
    log_drift_to_mlflow(report)
```

This logs:
- `sentinel/overall_drift_score`
- `sentinel/overall_drift_status`
- `sentinel/feature/{name}/drift_score` for each feature

## Complete Workflow

```python
"""Complete MLflow + Sentinel workflow."""

import mlflow
import mlflow.sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
import pandas as pd

from sentinel.sdk import SentinelClient
from sentinel.integrations.mlflow import (
    MLflowIntegration,
    SentinelMLflowCallback,
    load_monitored_model,
    log_drift_to_mlflow,
)


def main():
    # Setup
    mlflow.set_tracking_uri("http://localhost:5000")
    sentinel = SentinelClient("http://localhost:8000")

    # Load data
    df = pd.read_csv("data.csv")
    X = df[["age", "income", "tenure"]]
    y = df["target"]
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2)

    # Create Sentinel callback
    callback = SentinelMLflowCallback(
        sentinel_client=sentinel,
        model_name="churn-predictor",
        version="1.0.0",
    )

    # Train and log
    with mlflow.start_run() as run:
        # Train model
        model = RandomForestClassifier(n_estimators=100)
        model.fit(X_train, y_train)

        # Log to MLflow
        mlflow.sklearn.log_model(
            model,
            "model",
            registered_model_name="churn-predictor",
        )

        # Set reference in Sentinel
        sentinel_model = callback.on_training_end(X_train, y_train, model)
        print(f"Sentinel model: {sentinel_model.id}")

    # Deploy with monitoring
    monitored_model = load_monitored_model(
        model_uri="models:/churn-predictor/latest",
        sentinel_client=sentinel,
        sample_rate=0.1,
    )

    # Serve predictions (in production)
    for request in production_requests:
        prediction = monitored_model.predict(request.features)
        yield prediction

    # Periodic drift check
    report = sentinel.trigger_drift_check(sentinel_model.id)

    # Log drift metrics to MLflow
    with mlflow.start_run():
        log_drift_to_mlflow(report)
        mlflow.log_metric("needs_retraining", 1 if report.overall_status == "critical" else 0)


if __name__ == "__main__":
    main()
```

## MLflowModelWrapper

For more control, use the wrapper directly:

```python
from sentinel.integrations.mlflow import MLflowModelWrapper
import mlflow.pyfunc

# Load base model
base_model = mlflow.pyfunc.load_model("models:/my-model/Production")

# Wrap with Sentinel
wrapper = MLflowModelWrapper(
    model=base_model,
    sentinel_client=sentinel,
    sentinel_model_id=model_id,
    feature_names=["age", "income", "tenure"],
    sample_rate=1.0,  # Log all predictions
)

# Use wrapper
predictions = wrapper.predict(X_test)
# All predictions logged to Sentinel
```

## Configuration Options

### Sample Rate

Control what percentage of predictions are logged:

```python
# Log 10% of predictions (for high-volume systems)
model = load_monitored_model(..., sample_rate=0.1)

# Log all predictions (for low-volume or critical systems)
model = load_monitored_model(..., sample_rate=1.0)
```

### Async Logging

For non-blocking prediction logging:

```python
from sentinel.sdk import AsyncSentinelClient

async_client = AsyncSentinelClient("http://localhost:8000")

# Predictions logged asynchronously
model = load_monitored_model(
    model_uri="models:/my-model/Production",
    sentinel_client=async_client,
    async_logging=True,
)
```

### Batch Logging

For batch inference:

```python
wrapper = MLflowModelWrapper(
    model=base_model,
    sentinel_client=sentinel,
    sentinel_model_id=model_id,
    batch_size=100,  # Log in batches of 100
)
```

## Environment Variables

Configure via environment:

```bash
export MLFLOW_TRACKING_URI=http://localhost:5000
export SENTINEL_API_URL=http://localhost:8000
export SENTINEL_MLFLOW_SAMPLE_RATE=0.1
```

## Troubleshooting

### "Model signature not found"

MLflow model needs a signature for feature inference:

```python
from mlflow.models.signature import infer_signature

signature = infer_signature(X_train, model.predict(X_train))
mlflow.sklearn.log_model(model, "model", signature=signature)
```

### "Model not found in registry"

Ensure the model is registered:

```python
# Register model
mlflow.sklearn.log_model(
    model,
    "model",
    registered_model_name="my-model",  # This registers it
)

# Then sync
integration.sync_models(stage="None")  # "None" for unassigned stage
```

### "Feature mismatch"

Sentinel and MLflow features must align:

```python
# Check MLflow signature
import mlflow.pyfunc
model = mlflow.pyfunc.load_model("models:/my-model/Production")
print(model.metadata.signature)

# Verify matches Sentinel
sentinel_model = sentinel.get_model(model_id)
print([f.name for f in sentinel_model.features])
```

## Next Steps

- [Prometheus/Grafana](/docs/guides/prometheus-grafana) - Metrics visualization
- [Alerting Setup](/docs/guides/alerting-setup) - Configure notifications
- [Production Deployment](/docs/guides/production-deployment) - Best practices

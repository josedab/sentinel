---
sidebar_position: 2
title: Quickstart
description: Get started with Sentinel in 5 minutes using Python.
---

# Quickstart

This guide will get you monitoring your first ML model in 5 minutes.

## Prerequisites

- Python 3.10+
- A machine learning model you want to monitor

## Step 1: Install Sentinel

```bash
pip install sentinel-ml[cli]
```

## Step 2: Start the API Server

In one terminal:

```bash
sentinel-api
```

You should see:

```
INFO:     Started server process
INFO:     Uvicorn running on http://127.0.0.1:8000
```

## Step 3: Register Your Model

In a Python script or notebook:

```python
from sentinel.sdk import SentinelClient
from sentinel.core.models import Feature
from sentinel.core.types import DataType

# Connect to Sentinel
client = SentinelClient("http://localhost:8000")

# Register your model with its features
model = client.register_model(
    name="my-classifier",
    version="1.0.0",
    features=[
        Feature(name="age", data_type=DataType.NUMERIC),
        Feature(name="income", data_type=DataType.NUMERIC),
        Feature(name="category", data_type=DataType.CATEGORICAL),
    ],
    prediction_type="classification",
)

print(f"Model registered: {model.id}")
```

## Step 4: Set Reference Data

Set the baseline distribution from your training data:

```python
# Set reference statistics (from your training set)
client.set_reference_data(
    model_id=model.id,
    feature_statistics={
        "age": {
            "mean": 35,
            "std": 12,
            "min": 18,
            "max": 80,
        },
        "income": {
            "mean": 55000,
            "std": 25000,
            "min": 15000,
            "max": 200000,
        },
        "category": {
            "categories": ["A", "B", "C"],
            "counts": [400, 350, 250],
        },
    },
    n_samples=1000,
)
```

## Step 5: Log Predictions

As your model makes predictions in production, log them:

```python
# Log individual predictions
client.log_prediction(
    model_id=model.id,
    features={
        "age": 28,
        "income": 45000,
        "category": "A",
    },
    prediction=1,
    prediction_proba=[0.3, 0.7],
)

# Or log in batches for better performance
predictions = [
    {
        "features": {"age": 35, "income": 60000, "category": "B"},
        "prediction": 0,
    },
    {
        "features": {"age": 42, "income": 75000, "category": "A"},
        "prediction": 1,
    },
]
client.log_predictions_batch(model_id=model.id, predictions=predictions)
```

## Step 6: Check Drift Status

Check if your model's input data has drifted:

```python
# Get current drift status
status = client.get_drift_status(model.id)

print(f"Status: {status['status']}")
print(f"Overall Score: {status['overall_score']}")

# Trigger a manual drift check
report = client.trigger_drift_check(model.id)

for feature_result in report.feature_results:
    print(f"  {feature_result.feature_name}: {feature_result.drift_score:.4f}")
```

## Using the Decorator

For automatic prediction logging, use the decorator:

```python
from sentinel.sdk import monitor_prediction, set_global_client

# Set the global client (typically at app startup)
set_global_client(client)

# Decorate your prediction function
@monitor_prediction(model_id=model.id)
def predict(features: dict) -> int:
    # Your actual model prediction logic
    return my_model.predict([list(features.values())])[0]

# Now predictions are automatically logged
result = predict({"age": 30, "income": 50000, "category": "A"})
```

## Using the CLI

Check drift from the command line:

```bash
# Initialize CLI config
sentinel init --api-url http://localhost:8000

# Check connectivity
sentinel doctor

# List models
sentinel models list

# Check drift status
sentinel drift status <model-id>

# List alerts
sentinel alerts list
```

## What's Next?

- [Docker Quickstart](/docs/getting-started/docker-quickstart) - Run with demo data
- [Core Concepts](/docs/core-concepts/drift-detection) - Understand drift detection
- [scikit-learn Integration](/docs/guides/sklearn-integration) - Monitor sklearn models
- [Alerting Setup](/docs/guides/alerting-setup) - Configure Slack/PagerDuty alerts

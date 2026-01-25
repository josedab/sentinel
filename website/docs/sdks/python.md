---
sidebar_position: 1
title: Python SDK
description: Complete reference for the Sentinel Python SDK.
---

# Python SDK

The Python SDK provides both synchronous and asynchronous clients for interacting with Sentinel.

## Installation

```bash
pip install sentinel-ml
```

## Quick Start

```python
from sentinel.sdk import SentinelClient

client = SentinelClient("http://localhost:8000")

# Register model
model = client.register_model(
    name="my-model",
    version="1.0.0",
    features=[...],
)

# Log predictions
client.log_prediction(
    model_id=model.id,
    features={"age": 35, "income": 50000},
    prediction=1,
)

# Check drift
status = client.get_drift_status(model.id)
```

## Synchronous Client

### Initialization

```python
from sentinel.sdk import SentinelClient

# Basic initialization
client = SentinelClient("http://localhost:8000")

# With API key
client = SentinelClient(
    base_url="http://localhost:8000",
    api_key="your-api-key",
)

# With custom timeout
client = SentinelClient(
    base_url="http://localhost:8000",
    timeout=30.0,  # seconds
)
```

### Model Operations

```python
from sentinel.core.models import Feature
from sentinel.core.types import DataType

# Register model
model = client.register_model(
    name="fraud-detector",
    version="1.0.0",
    features=[
        Feature(name="amount", data_type=DataType.NUMERIC),
        Feature(name="category", data_type=DataType.CATEGORICAL),
    ],
    prediction_type="classification",
    description="Fraud detection model",
)

# Get model
model = client.get_model(model_id)

# List models
models = client.list_models()
models = client.list_models(limit=10, offset=0)

# Update model
client.update_model(
    model_id=model.id,
    description="Updated description",
    alert_on_warning=True,
)

# Delete model
client.delete_model(model_id)
```

### Reference Data

```python
# Set reference data
client.set_reference_data(
    model_id=model.id,
    feature_statistics={
        "amount": {
            "mean": 150.0,
            "std": 75.0,
            "min": 0.0,
            "max": 10000.0,
        },
        "category": {
            "categories": ["A", "B", "C"],
            "counts": [400, 350, 250],
        },
    },
    n_samples=1000,
)

# Get reference data
ref_data = client.get_reference_data(model_id)
```

### Predictions

```python
# Log single prediction
prediction_id = client.log_prediction(
    model_id=model.id,
    features={"amount": 150.0, "category": "A"},
    prediction=1,
    prediction_proba=[0.3, 0.7],
    metadata={"request_id": "abc123"},
)

# Log batch predictions
client.log_predictions_batch(
    model_id=model.id,
    predictions=[
        {
            "features": {"amount": 100.0, "category": "B"},
            "prediction": 0,
        },
        {
            "features": {"amount": 500.0, "category": "A"},
            "prediction": 1,
        },
    ],
)

# Get predictions
predictions = client.get_predictions(
    model_id=model.id,
    limit=100,
    offset=0,
)
```

### Drift Detection

```python
# Get current drift status
status = client.get_drift_status(model_id)
print(f"Status: {status['status']}")
print(f"Score: {status['overall_score']}")

# Trigger drift check
report = client.trigger_drift_check(model_id)

for feature in report.feature_results:
    print(f"{feature.feature_name}: {feature.drift_score:.4f} ({feature.status})")

# Get drift history
history = client.get_drift_history(
    model_id=model.id,
    limit=10,
)
```

### Alerts

```python
# List alerts
alerts = client.list_alerts()
alerts = client.list_alerts(
    model_id=model.id,
    severity="critical",
    acknowledged=False,
)

# Acknowledge alert
client.acknowledge_alert(
    alert_id="alert-123",
    acknowledged_by="user@example.com",
    note="Investigated - expected seasonal drift",
)

# Get alert summary
summary = client.get_alert_summary()
```

## Async Client

For async applications:

```python
from sentinel.sdk import AsyncSentinelClient
import asyncio

async def main():
    client = AsyncSentinelClient("http://localhost:8000")

    # All methods are async
    model = await client.register_model(
        name="async-model",
        version="1.0.0",
        features=[...],
    )

    await client.log_prediction(
        model_id=model.id,
        features={"age": 35},
        prediction=1,
    )

    status = await client.get_drift_status(model.id)
    print(status)

asyncio.run(main())
```

## Decorators

### @monitor_prediction

Automatically log predictions:

```python
from sentinel.sdk import SentinelClient, monitor_prediction, set_global_client

client = SentinelClient("http://localhost:8000")
set_global_client(client)

@monitor_prediction(model_id="your-model-id")
def predict(features: dict) -> int:
    # Your prediction logic
    return model.predict([[features["age"], features["income"]]])[0]

# Predictions are automatically logged
result = predict({"age": 35, "income": 50000})
```

### With Probability

```python
@monitor_prediction(model_id="model-id", log_proba=True)
def predict_proba(features: dict) -> tuple[int, list[float]]:
    X = [[features["age"], features["income"]]]
    prediction = model.predict(X)[0]
    proba = model.predict_proba(X)[0].tolist()
    return prediction, proba
```

### With Sampling

```python
@monitor_prediction(model_id="model-id", sample_rate=0.1)
def predict(features: dict) -> int:
    # Only 10% of predictions logged
    return model.predict([[features["age"]]])[0]
```

## Error Handling

```python
from sentinel.exceptions import (
    SentinelError,
    ConnectionError,
    ModelNotFoundError,
    ReferenceDataNotFoundError,
    InsufficientDataError,
    ValidationError,
)

try:
    status = client.get_drift_status(model_id)
except ConnectionError as e:
    print(f"Cannot connect to Sentinel: {e}")
except ModelNotFoundError as e:
    print(f"Model not found: {e.model_id}")
except ReferenceDataNotFoundError as e:
    print("Reference data not set")
except InsufficientDataError as e:
    print(f"Need {e.required} samples, have {e.available}")
except SentinelError as e:
    print(f"Sentinel error: {e}")
```

## Configuration

### Global Client

```python
from sentinel.sdk import set_global_client, get_global_client

# Set global client
client = SentinelClient("http://localhost:8000")
set_global_client(client)

# Use anywhere
from sentinel.sdk import get_global_client
client = get_global_client()
```

### From Environment

```python
from sentinel.sdk import SentinelClient

# Uses SENTINEL_API_URL and SENTINEL_API_KEY
client = SentinelClient.from_env()
```

## Type Hints

The SDK is fully typed:

```python
from sentinel.sdk import SentinelClient
from sentinel.core.models import Model, Feature, DriftReport, Alert
from sentinel.core.types import DataType, DriftStatus

def process_model(client: SentinelClient, model_id: str) -> DriftReport:
    report = client.trigger_drift_check(model_id)
    return report
```

## Best Practices

### 1. Connection Reuse

```python
# Good: Reuse client
client = SentinelClient("http://localhost:8000")
for request in requests:
    client.log_prediction(...)

# Avoid: Creating new client per request
for request in requests:
    client = SentinelClient("...")  # Don't do this
    client.log_prediction(...)
```

### 2. Batch Logging

```python
# Good: Batch logging
predictions = []
for request in requests:
    result = predict(request)
    predictions.append({"features": request, "prediction": result})

    if len(predictions) >= 100:
        client.log_predictions_batch(model_id, predictions)
        predictions = []

# Avoid: Individual logging in high-volume scenarios
for request in requests:
    client.log_prediction(...)  # Slower
```

### 3. Error Handling

```python
# Good: Handle specific errors
try:
    status = client.get_drift_status(model_id)
except ReferenceDataNotFoundError:
    # Set reference data first
    client.set_reference_data(model_id, stats, n_samples)
    status = client.get_drift_status(model_id)
```

## API Reference

### SentinelClient

| Method | Description |
|--------|-------------|
| `register_model()` | Register a new model |
| `get_model()` | Get model by ID |
| `list_models()` | List all models |
| `update_model()` | Update model properties |
| `delete_model()` | Delete a model |
| `set_reference_data()` | Set reference data |
| `get_reference_data()` | Get reference data |
| `log_prediction()` | Log a single prediction |
| `log_predictions_batch()` | Log batch of predictions |
| `get_predictions()` | Get predictions |
| `get_drift_status()` | Get current drift status |
| `trigger_drift_check()` | Trigger drift analysis |
| `get_drift_history()` | Get drift report history |
| `list_alerts()` | List alerts |
| `acknowledge_alert()` | Acknowledge an alert |
| `get_alert_summary()` | Get alert summary |

## Next Steps

- [Go SDK](/docs/sdks/go) - Go client
- [CLI](/docs/sdks/cli) - Command-line interface
- [API Reference](/docs/api-reference/overview) - REST API docs

---
sidebar_position: 1
title: Python SDK
description: Complete reference for the Sentinel Python SDK.
---

# Python SDK

The Python SDK provides both synchronous and asynchronous clients for interacting with Sentinel, plus decorators and wrappers for automatic prediction monitoring.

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

# Using context manager
with SentinelClient("http://localhost:8000") as client:
    model = client.register_model(name="my-model")
    # Client automatically closed on exit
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

# Get model by name
model = client.get_model_by_name("fraud-detector")

# List models
models, total = client.list_models()
models, total = client.list_models(page=1, page_size=50)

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
count = client.log_predictions_batch(
    predictions=[
        {
            "model_id": model.id,
            "features": {"amount": 100.0, "category": "B"},
            "prediction": 0,
        },
        {
            "model_id": model.id,
            "features": {"amount": 500.0, "category": "A"},
            "prediction": 1,
        },
    ],
)

# Get predictions
predictions, total = client.get_predictions(
    model_id=model.id,
    start_time=datetime(2024, 1, 1),
    end_time=datetime.utcnow(),
    page=1,
    page_size=100,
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
reports, total = client.get_drift_history(
    model_id=model.id,
    page=1,
    page_size=10,
)
```

### Alerts

```python
# List alerts
alerts, total = client.list_alerts()
alerts, total = client.list_alerts(
    model_id=model.id,
    acknowledged=False,
)

# Acknowledge alert
client.acknowledge_alert(
    alert_id="alert-123",
    acknowledged_by="user@example.com",
)
```

## Async Client

The `AsyncSentinelClient` provides the same API with async/await support for high-performance applications.

### Basic Usage

```python
from sentinel.sdk import AsyncSentinelClient
import asyncio

async def main():
    async with AsyncSentinelClient("http://localhost:8000") as client:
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

### Parallel Prediction Logging

For high-throughput scenarios, log predictions in parallel:

```python
import asyncio
from sentinel.sdk import AsyncSentinelClient

async def log_predictions_parallel(client, model_id, predictions):
    """Log multiple predictions concurrently."""
    tasks = [
        client.log_prediction(
            model_id=model_id,
            features=p["features"],
            prediction=p["prediction"],
        )
        for p in predictions
    ]
    return await asyncio.gather(*tasks, return_exceptions=True)

async def main():
    async with AsyncSentinelClient("http://localhost:8000") as client:
        predictions = [
            {"features": {"age": 25}, "prediction": 0},
            {"features": {"age": 35}, "prediction": 1},
            {"features": {"age": 45}, "prediction": 0},
        ]

        results = await log_predictions_parallel(
            client, "model-id", predictions
        )

        # Check for errors
        errors = [r for r in results if isinstance(r, Exception)]
        if errors:
            print(f"{len(errors)} predictions failed")
```

### High-Throughput Pattern

For production workloads with very high prediction volumes:

```python
import asyncio
from sentinel.sdk import AsyncSentinelClient

class HighThroughputMonitor:
    """Monitor with batching and background logging."""

    def __init__(self, client: AsyncSentinelClient, model_id: str):
        self.client = client
        self.model_id = model_id
        self.buffer = []
        self.batch_size = 100
        self._lock = asyncio.Lock()

    async def log(self, features: dict, prediction: any):
        """Add prediction to buffer."""
        async with self._lock:
            self.buffer.append({
                "model_id": self.model_id,
                "features": features,
                "prediction": prediction,
            })

            if len(self.buffer) >= self.batch_size:
                await self._flush()

    async def _flush(self):
        """Flush buffer to Sentinel."""
        if not self.buffer:
            return

        to_send = self.buffer.copy()
        self.buffer.clear()

        await self.client.log_predictions_batch(to_send)

    async def close(self):
        """Flush remaining and close."""
        async with self._lock:
            await self._flush()

# Usage
async def main():
    async with AsyncSentinelClient("http://localhost:8000") as client:
        monitor = HighThroughputMonitor(client, "model-id")

        # Log many predictions
        for i in range(1000):
            await monitor.log(
                features={"feature": i},
                prediction=i % 2,
            )

        await monitor.close()
```

### Background Monitoring Task

Run drift checks periodically in the background:

```python
import asyncio
from sentinel.sdk import AsyncSentinelClient

async def background_drift_monitor(
    client: AsyncSentinelClient,
    model_ids: list[str],
    interval_seconds: int = 300,
):
    """Check drift for models periodically."""
    while True:
        for model_id in model_ids:
            try:
                status = await client.get_drift_status(model_id)
                if status["status"] in ("warning", "critical"):
                    print(f"Drift alert: {model_id} - {status['status']}")
            except Exception as e:
                print(f"Error checking {model_id}: {e}")

        await asyncio.sleep(interval_seconds)

async def main():
    async with AsyncSentinelClient("http://localhost:8000") as client:
        # Run monitor in background
        monitor_task = asyncio.create_task(
            background_drift_monitor(client, ["model-1", "model-2"])
        )

        # Your main application logic
        # ...

        # Cancel on shutdown
        monitor_task.cancel()
```

## MonitoredModel Wrapper

The `MonitoredModel` class wraps any model object and automatically logs predictions.

### Basic Usage

```python
from sentinel.sdk import SentinelClient, MonitoredModel
from sklearn.ensemble import RandomForestClassifier

# Train your model
sklearn_model = RandomForestClassifier()
sklearn_model.fit(X_train, y_train)

# Wrap with monitoring
client = SentinelClient("http://localhost:8000")

monitored = MonitoredModel(
    model=sklearn_model,
    model_id="fraud-detector-v1",
    client=client,
)

# Predictions are automatically logged
result = monitored.predict(X_test)
```

### With Feature Names

```python
monitored = MonitoredModel(
    model=sklearn_model,
    model_id="fraud-detector-v1",
    client=client,
    feature_names=["age", "income", "credit_score"],
)

# Features will be logged with names
result = monitored.predict([[25, 50000, 720]])
# Logs: {"age": 25, "income": 50000, "credit_score": 720}
```

### Custom Predict Method

For models with non-standard method names:

```python
# Model with custom method name
class CustomModel:
    def make_inference(self, X):
        return [1, 0, 1]

model = CustomModel()

monitored = MonitoredModel(
    model=model,
    model_id="custom-model",
    client=client,
    predict_method="make_inference",  # Custom method name
    proba_method=None,  # No probability method
)

result = monitored.make_inference([[1, 2, 3]])
```

### With Probability Logging

```python
monitored = MonitoredModel(
    model=sklearn_model,
    model_id="fraud-detector-v1",
    client=client,
    proba_method="predict_proba",  # Default
)

# Both prediction and probabilities are logged
result = monitored.predict(X_test)
```

### Accessing Wrapped Model

```python
# MonitoredModel proxies attribute access
monitored = MonitoredModel(model=sklearn_model, model_id="id", client=client)

# Access model attributes
print(monitored.n_estimators)  # Accesses sklearn_model.n_estimators
print(monitored.feature_importances_)  # Accesses sklearn_model.feature_importances_
```

## Decorators

### @monitor_prediction

The `@monitor_prediction` decorator automatically logs predictions from decorated functions.

#### Basic Usage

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

#### With Feature Extractor

For functions that don't receive features as a dict:

```python
def extract_features(X, **kwargs):
    """Extract features from numpy array."""
    return {
        "feature_0": float(X[0][0]),
        "feature_1": float(X[0][1]),
        "feature_2": float(X[0][2]),
    }

@monitor_prediction(
    model_id="model-id",
    feature_extractor=extract_features,
)
def predict(X):
    return model.predict(X)

# Call with numpy array
import numpy as np
result = predict(np.array([[1.0, 2.0, 3.0]]))
# Logs features as: {"feature_0": 1.0, "feature_1": 2.0, "feature_2": 3.0}
```

#### With Probability Extractor

When your prediction returns probabilities:

```python
def extract_proba(result):
    """Extract probabilities from prediction result."""
    if isinstance(result, tuple):
        return result[1]  # (prediction, probabilities)
    return None

@monitor_prediction(
    model_id="model-id",
    proba_extractor=extract_proba,
)
def predict_with_proba(features: dict) -> tuple:
    X = [[features["age"], features["income"]]]
    prediction = model.predict(X)[0]
    proba = model.predict_proba(X)[0].tolist()
    return prediction, proba

result = predict_with_proba({"age": 35, "income": 50000})
# Returns (1, [0.3, 0.7]) and logs both
```

#### Using Model Name

Look up model by name instead of ID:

```python
@monitor_prediction(model_name="fraud-detector")
def predict(features: dict) -> int:
    return model.predict([[features["age"]]])[0]
```

#### Error Handling

Control error behavior:

```python
# Log errors but don't raise (default)
@monitor_prediction(model_id="model-id", log_errors=True)
def predict(features: dict) -> int:
    return model.predict(features)

# Raise errors if logging fails
@monitor_prediction(model_id="model-id", log_errors=False)
def predict_strict(features: dict) -> int:
    return model.predict(features)
```

#### With Explicit Client

Use a specific client instead of global:

```python
client = SentinelClient("http://localhost:8000")

@monitor_prediction(model_id="model-id", client=client)
def predict(features: dict) -> int:
    return model.predict(features)
```

## Global Client Management

### Setting Global Client

```python
from sentinel.sdk import set_global_client, get_global_client, SentinelClient

# Set once at application startup
client = SentinelClient(
    base_url="http://localhost:8000",
    api_key="your-api-key",
)
set_global_client(client)

# Use anywhere via decorators or get_global_client()
from sentinel.sdk import get_global_client

client = get_global_client()
client.log_prediction(...)
```

### From Environment Variables

```python
from sentinel.sdk import SentinelClient
import os

# Environment variables
# SENTINEL_API_URL=http://localhost:8000
# SENTINEL_API_KEY=your-key

client = SentinelClient(
    base_url=os.environ.get("SENTINEL_API_URL", "http://localhost:8000"),
    api_key=os.environ.get("SENTINEL_API_KEY"),
)
```

### Application Lifecycle

```python
from contextlib import contextmanager
from sentinel.sdk import SentinelClient, set_global_client

@contextmanager
def sentinel_context(base_url: str, api_key: str = None):
    """Context manager for Sentinel client lifecycle."""
    client = SentinelClient(base_url=base_url, api_key=api_key)
    set_global_client(client)
    try:
        yield client
    finally:
        client.close()
        set_global_client(None)

# Usage
with sentinel_context("http://localhost:8000", "api-key") as client:
    # Use client or decorators
    pass
```

## Error Handling

```python
from sentinel.exceptions import (
    SentinelError,
    ConnectionError,
    APIError,
    ModelNotFoundError,
    ReferenceDataNotFoundError,
    InsufficientDataError,
    ValidationError,
)

try:
    status = client.get_drift_status(model_id)
except ConnectionError as e:
    print(f"Cannot connect to Sentinel at {e.url}: {e.message}")
except APIError as e:
    print(f"API error {e.status_code}: {e.detail}")
except ModelNotFoundError as e:
    print(f"Model not found: {e.model_id}")
except ReferenceDataNotFoundError as e:
    print("Reference data not set - please set reference first")
except InsufficientDataError as e:
    print(f"Need {e.required} samples, have {e.available}")
except ValidationError as e:
    print(f"Invalid input: {e.errors}")
except SentinelError as e:
    print(f"Sentinel error: {e}")
```

### Retry Logic

```python
from tenacity import retry, stop_after_attempt, wait_exponential
from sentinel.exceptions import ConnectionError, APIError

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    retry=lambda e: isinstance(e, (ConnectionError, APIError)),
)
def log_with_retry(client, model_id, features, prediction):
    return client.log_prediction(
        model_id=model_id,
        features=features,
        prediction=prediction,
    )
```

## Type Hints

The SDK is fully typed:

```python
from sentinel.sdk import SentinelClient, AsyncSentinelClient
from sentinel.core.models import Model, Feature, DriftReport, Alert
from sentinel.core.types import DataType, DriftStatus

def process_model(client: SentinelClient, model_id: str) -> DriftReport:
    report = client.trigger_drift_check(model_id)
    return report

async def process_async(client: AsyncSentinelClient, model_id: str) -> dict:
    status = await client.get_drift_status(model_id)
    return status
```

## Best Practices

### 1. Connection Reuse

```python
# Good: Reuse client instance
client = SentinelClient("http://localhost:8000")
for request in requests:
    client.log_prediction(...)

# Avoid: Creating new client per request
for request in requests:
    client = SentinelClient("...")  # Don't do this
    client.log_prediction(...)
```

### 2. Batch Logging for High Volume

```python
# Good: Batch logging for many predictions
predictions = []
for request in requests:
    result = predict(request)
    predictions.append({
        "model_id": model_id,
        "features": request,
        "prediction": result,
    })

    if len(predictions) >= 100:
        client.log_predictions_batch(predictions)
        predictions = []

# Flush remaining
if predictions:
    client.log_predictions_batch(predictions)
```

### 3. Use MonitoredModel for Simplicity

```python
# Good: Use MonitoredModel for clean integration
monitored = MonitoredModel(model, model_id, client)
result = monitored.predict(X)

# Instead of: Manual logging everywhere
result = model.predict(X)
client.log_prediction(model_id, features, result)
```

### 4. Handle Logging Failures Gracefully

```python
# Don't let monitoring failures break predictions
@monitor_prediction(model_id="model-id", log_errors=True)
def predict(features):
    return model.predict(features)

# Predictions still work even if Sentinel is down
```

### 5. Use Async for High Throughput

```python
# For high-volume async applications
async with AsyncSentinelClient("http://localhost:8000") as client:
    tasks = [
        client.log_prediction(model_id, f, p)
        for f, p in zip(features_batch, predictions_batch)
    ]
    await asyncio.gather(*tasks, return_exceptions=True)
```

## API Reference

### SentinelClient Methods

| Method | Description |
|--------|-------------|
| `health_check()` | Check API health |
| `readiness_check()` | Check API readiness |
| `register_model()` | Register a new model |
| `get_model()` | Get model by ID |
| `get_model_by_name()` | Get model by name |
| `list_models()` | List all models |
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

### MonitoredModel Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `model` | Any | Required | Model to wrap |
| `model_id` | str | Required | Sentinel model ID |
| `client` | SentinelClient | Required | Client instance |
| `predict_method` | str | "predict" | Prediction method name |
| `proba_method` | str | "predict_proba" | Probability method name |
| `feature_names` | list[str] | None | Feature names for logging |

### @monitor_prediction Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `model_id` | str | None | Model ID (or use model_name) |
| `model_name` | str | None | Model name to look up |
| `client` | SentinelClient | None | Client (uses global if None) |
| `feature_extractor` | Callable | None | Function to extract features |
| `proba_extractor` | Callable | None | Function to extract probabilities |
| `log_errors` | bool | True | Log errors vs raise |
| `async_logging` | bool | False | Log asynchronously (future) |

## Next Steps

- [Go SDK](/docs/sdks/go) - Go client
- [CLI](/docs/sdks/cli) - Command-line interface
- [API Reference](/docs/api-reference/overview) - REST API docs
- [sklearn Integration](/docs/guides/sklearn-integration) - scikit-learn guide
- [PyTorch Integration](/docs/guides/pytorch-integration) - PyTorch guide

# Python SDK Reference

The Sentinel Python SDK provides a convenient interface for interacting with the Sentinel API.

## Installation

```bash
pip install sentinel-ml
```

## SentinelClient

The main synchronous client for interacting with Sentinel.

### Initialization

```python
from sentinel.sdk import SentinelClient

client = SentinelClient(
    base_url="http://localhost:8000",
    api_key="your-api-key",  # Optional
    timeout=30.0,            # Request timeout in seconds
)
```

### Context Manager

```python
with SentinelClient("http://localhost:8000") as client:
    models, _ = client.list_models()
```

### Methods

#### Health

```python
# Health check
health = client.health_check()

# Readiness check
ready = client.readiness_check()
```

#### Models

```python
from sentinel.core.models import Feature
from sentinel.core.types import DataType

# Register a model
model = client.register_model(
    name="my-model",
    version="1.0.0",
    description="Model description",
    features=[
        Feature(name="age", data_type=DataType.NUMERIC),
        Feature(name="category", data_type=DataType.CATEGORICAL),
    ],
    prediction_type="classification",
    drift_check_interval_minutes=60,
)

# Get model by ID
model = client.get_model(model_id)

# Get model by name
model = client.get_model_by_name("my-model")

# List models
models, total = client.list_models(page=1, page_size=50)

# Delete model
client.delete_model(model_id)
```

#### Reference Data

```python
# Set reference data
ref = client.set_reference_data(
    model_id=model.id,
    feature_statistics={
        "age": {"mean": 35, "std": 12},
        "category": {"categories": ["A", "B"], "counts": [60, 40]},
    },
    n_samples=1000,
)

# Get reference data
ref = client.get_reference_data(model_id)
```

#### Predictions

```python
from datetime import datetime

# Log single prediction
pred_id = client.log_prediction(
    model_id=model.id,
    features={"age": 28, "category": "A"},
    prediction=1,
    prediction_proba=[0.3, 0.7],
    timestamp=datetime.utcnow(),
    metadata={"source": "api"},
)

# Log batch predictions
count = client.log_predictions_batch([
    {"model_id": model.id, "features": {...}, "prediction": 0},
    {"model_id": model.id, "features": {...}, "prediction": 1},
])

# Query predictions
predictions, total = client.get_predictions(
    model_id=model.id,
    start_time=datetime(2024, 1, 1),
    end_time=datetime.utcnow(),
)
```

#### Drift

```python
# Get current status
status = client.get_drift_status(model_id)

# Trigger drift check
report = client.trigger_drift_check(
    model_id,
    start_time=datetime(2024, 1, 1),
    end_time=datetime.utcnow(),
)

# Get history
reports, total = client.get_drift_history(model_id)
```

#### Alerts

```python
# List alerts
alerts, total = client.list_alerts(
    model_id=model_id,
    acknowledged=False,
)

# Acknowledge alert
alert = client.acknowledge_alert(
    alert_id=alert.id,
    acknowledged_by="operator@example.com",
)
```

## AsyncSentinelClient

Asynchronous client for use with asyncio.

```python
from sentinel.sdk import AsyncSentinelClient

async def main():
    async with AsyncSentinelClient("http://localhost:8000") as client:
        models, _ = await client.list_models()
        status = await client.get_drift_status(model_id)
```

## Decorators

### monitor_prediction

Automatically log predictions from decorated functions.

```python
from sentinel.sdk import monitor_prediction, set_global_client

set_global_client(client)

@monitor_prediction(
    model_id="model-uuid",
    feature_extractor=lambda x: x,  # Extract features from input
    proba_extractor=lambda p: p["probabilities"],  # Extract probas from output
    log_errors=True,  # Log errors instead of raising
)
def predict(features: dict) -> dict:
    return model.predict(features)
```

### MonitoredModel

Wrapper class for automatic prediction logging.

```python
from sentinel.sdk import MonitoredModel

monitored = MonitoredModel(
    model=sklearn_model,
    model_id="model-uuid",
    client=client,
    predict_method="predict",
    proba_method="predict_proba",
    feature_names=["age", "income", "score"],
)

# Predictions are automatically logged
result = monitored.predict(X)
```

## Global Client

Set a global client for use by decorators:

```python
from sentinel.sdk import set_global_client, get_global_client

# Set global client
set_global_client(client)

# Get global client
client = get_global_client()
```

## Exceptions

```python
from sentinel.exceptions import (
    SentinelError,      # Base exception
    APIError,           # API returned an error
    ConnectionError,    # Could not connect to API
    ValidationError,    # Invalid input data
)

try:
    client.get_model("invalid-id")
except APIError as e:
    print(f"API Error: {e.message}, Status: {e.status_code}")
except ConnectionError as e:
    print(f"Connection failed: {e}")
```

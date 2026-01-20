# Quick Start

This guide will get you up and running with Sentinel in minutes.

## 1. Start the API Server

```bash
sentinel-api
```

The API will be available at `http://localhost:8000`. You can view the interactive API documentation at `http://localhost:8000/docs`.

## 2. Register a Model

```python
from sentinel.sdk import SentinelClient
from sentinel.core.models import Feature
from sentinel.core.types import DataType

# Create client
client = SentinelClient("http://localhost:8000")

# Define your features
features = [
    Feature(name="age", data_type=DataType.NUMERIC, importance=0.8),
    Feature(name="income", data_type=DataType.NUMERIC, importance=0.9),
    Feature(name="category", data_type=DataType.CATEGORICAL, importance=0.5),
]

# Register the model
model = client.register_model(
    name="my-classifier",
    version="1.0.0",
    features=features,
    prediction_type="classification",
)

print(f"Model registered with ID: {model.id}")
```

## 3. Set Reference Data

Reference data establishes the baseline distribution for drift detection:

```python
# Set reference statistics (from your training data)
client.set_reference_data(
    model_id=model.id,
    feature_statistics={
        "age": {"mean": 35, "std": 12, "min": 18, "max": 80},
        "income": {"mean": 55000, "std": 25000, "min": 0, "max": 500000},
        "category": {
            "categories": ["A", "B", "C"],
            "counts": [400, 350, 250],
        },
    },
    n_samples=1000,
)
```

## 4. Log Predictions

Log predictions as they happen in production:

```python
# Log individual predictions
client.log_prediction(
    model_id=model.id,
    features={"age": 28, "income": 45000, "category": "A"},
    prediction=1,
    prediction_proba=[0.3, 0.7],
)

# Or use the decorator for automatic logging
from sentinel.sdk import monitor_prediction, set_global_client

set_global_client(client)

@monitor_prediction(model_id=model.id)
def predict(features):
    # Your model prediction logic
    return my_model.predict(features)
```

## 5. Check Drift Status

```python
# Get current drift status
status = client.get_drift_status(model.id)
print(f"Status: {status['status']}")
print(f"Overall Score: {status['overall_score']}")

# Trigger a manual drift check
report = client.trigger_drift_check(model.id)
print(f"Drifted features: {report.drifted_features}")
```

## 6. Start the Dashboard

```bash
sentinel-dashboard
```

Open `http://localhost:8501` in your browser to view the monitoring dashboard.

## Next Steps

- [Configuration Guide](configuration.md) - Customize thresholds and alerting
- [Core Concepts](../user-guide/concepts.md) - Understand how Sentinel works
- [Drift Detection](../user-guide/drift-detection.md) - Learn about detection algorithms

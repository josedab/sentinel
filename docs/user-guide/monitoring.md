# Monitoring

This guide covers how to set up continuous monitoring for your ML models with Sentinel.

## Monitoring Architecture

```
+-------------------+     +--------------------+     +-------------------+
|   Your ML App     | --> |   Sentinel SDK     | --> |   Sentinel API    |
|   (Predictions)   |     |   (Log Preds)      |     |   (Store & Check) |
+-------------------+     +--------------------+     +-------------------+
                                                             |
                                                    +--------v--------+
                                                    |    Scheduler    |
                                                    | (Periodic Check)|
                                                    +-----------------+
                                                             |
                                                    +--------v--------+
                                                    |  Alert Manager  |
                                                    +-----------------+
```

## Setting Up Monitoring

### 1. Register Your Model

```python
from sentinel.sdk import SentinelClient
from sentinel.core.models import Feature
from sentinel.core.types import DataType

client = SentinelClient("http://localhost:8000")

model = client.register_model(
    name="fraud-detector",
    version="2.1.0",
    features=[
        Feature(name="amount", data_type=DataType.NUMERIC, importance=0.9),
        Feature(name="merchant_id", data_type=DataType.CATEGORICAL),
        Feature(name="hour_of_day", data_type=DataType.NUMERIC),
    ],
    prediction_type="classification",
    drift_check_interval_minutes=60,
    min_samples_for_drift=100,
)
```

### 2. Set Reference Data

```python
# From your training data statistics
client.set_reference_data(
    model_id=model.id,
    feature_statistics={
        "amount": {
            "mean": 150.0,
            "std": 200.0,
            "min": 0.01,
            "max": 10000.0,
            "quantiles": {"25": 25.0, "50": 75.0, "75": 200.0},
        },
        "merchant_id": {
            "categories": ["retail", "food", "travel", "entertainment"],
            "counts": [4000, 3000, 2000, 1000],
        },
        "hour_of_day": {
            "mean": 14.0,
            "std": 5.0,
            "min": 0,
            "max": 23,
        },
    },
    n_samples=10000,
)
```

### 3. Log Predictions

#### Single Prediction

```python
client.log_prediction(
    model_id=model.id,
    features={
        "amount": 125.50,
        "merchant_id": "retail",
        "hour_of_day": 14,
    },
    prediction=0,  # Not fraud
    prediction_proba=[0.95, 0.05],
)
```

#### Batch Predictions

```python
predictions = [
    {
        "model_id": model.id,
        "features": {"amount": 50.0, "merchant_id": "food", "hour_of_day": 12},
        "prediction": 0,
        "prediction_proba": [0.98, 0.02],
    },
    {
        "model_id": model.id,
        "features": {"amount": 5000.0, "merchant_id": "travel", "hour_of_day": 3},
        "prediction": 1,
        "prediction_proba": [0.15, 0.85],
    },
]

count = client.log_predictions_batch(predictions)
print(f"Logged {count} predictions")
```

#### Using Decorators

```python
from sentinel.sdk import monitor_prediction, set_global_client

set_global_client(client)

@monitor_prediction(
    model_id=model.id,
    feature_extractor=lambda x: x,  # Features are already a dict
)
def predict_fraud(features: dict) -> int:
    return fraud_model.predict([features])[0]
```

## Monitoring Scheduler

The scheduler runs periodic drift checks in the background:

```python
from sentinel.monitor.scheduler import MonitoringScheduler

# Create scheduler
scheduler = MonitoringScheduler(
    storage=storage,
    on_drift_detected=handle_drift,
    on_check_complete=log_check_result,
)

# Register models
await scheduler.register_model(model_config)

# Start monitoring
await scheduler.start()

# ... later ...
await scheduler.stop()
```

### Callbacks

```python
async def handle_drift(report: DriftReport) -> None:
    """Called when drift is detected."""
    print(f"Drift detected in model {report.model_id}")
    print(f"Drifted features: {report.drifted_features}")
    # Trigger alerts, update dashboards, etc.

async def log_check_result(report: DriftReport) -> None:
    """Called after each drift check."""
    print(f"Check complete: {report.overall_status.value}")
```

## Manual Drift Checks

Trigger drift checks on-demand:

```python
# Via SDK
report = client.trigger_drift_check(model.id)
print(f"Status: {report.overall_status.value}")
print(f"Score: {report.overall_score:.4f}")

# Check specific time window
from datetime import datetime, timedelta

report = client.trigger_drift_check(
    model.id,
    start_time=datetime.utcnow() - timedelta(hours=24),
    end_time=datetime.utcnow(),
)
```

## Viewing Drift Status

### Current Status

```python
status = client.get_drift_status(model.id)
print(f"Status: {status['status']}")
print(f"Last Check: {status['last_check_time']}")
print(f"Overall Score: {status['overall_score']}")
```

### Historical Reports

```python
reports, total = client.get_drift_history(
    model.id,
    page=1,
    page_size=10,
)

for report in reports:
    print(f"{report.timestamp}: {report.overall_status.value} ({report.overall_score:.4f})")
```

## Best Practices

### Logging Frequency

| Use Case | Recommended Approach |
|----------|---------------------|
| Real-time serving | Log every prediction |
| Batch inference | Log batch at end |
| High volume (>1M/day) | Sample 1-10% |

### Check Intervals

| Model Criticality | Recommended Interval |
|-------------------|---------------------|
| Critical (fraud, safety) | 15-30 minutes |
| Standard | 1-4 hours |
| Low-priority | Daily |

### Sample Sizes

- **Minimum**: 100 samples for statistical significance
- **Recommended**: 1000+ samples for reliable detection
- **For rare categories**: Ensure sufficient samples per category

## Next Steps

- [Drift Detection](drift-detection.md) - Algorithm details
- [Alerting](alerting.md) - Configure notifications
- [Dashboard](dashboard.md) - Visualize monitoring data

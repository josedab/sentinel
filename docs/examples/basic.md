# Basic Examples

This page contains basic examples for common Sentinel use cases.

## Complete Workflow Example

```python
"""Complete example: Register model, log predictions, check drift."""

from sentinel.sdk import SentinelClient
from sentinel.core.models import Feature
from sentinel.core.types import DataType

# 1. Connect to Sentinel
client = SentinelClient("http://localhost:8000")

# 2. Define model features
features = [
    Feature(name="age", data_type=DataType.NUMERIC, importance=0.8),
    Feature(name="income", data_type=DataType.NUMERIC, importance=0.9),
    Feature(name="occupation", data_type=DataType.CATEGORICAL, importance=0.6),
]

# 3. Register model
model = client.register_model(
    name="loan-approval",
    version="1.0.0",
    features=features,
    prediction_type="classification",
    warning_threshold=0.1,
    critical_threshold=0.2,
)
print(f"Model registered: {model.id}")

# 4. Set reference data (from training set)
client.set_reference_data(
    model_id=model.id,
    feature_statistics={
        "age": {"mean": 35, "std": 12, "min": 18, "max": 75},
        "income": {"mean": 55000, "std": 25000, "min": 15000, "max": 250000},
        "occupation": {
            "categories": ["engineer", "teacher", "doctor", "other"],
            "counts": [300, 250, 150, 300],
        },
    },
    n_samples=1000,
)

# 5. Log predictions (in production)
for i in range(100):
    client.log_prediction(
        model_id=model.id,
        features={
            "age": 28 + i % 20,
            "income": 45000 + (i * 500),
            "occupation": ["engineer", "teacher", "doctor", "other"][i % 4],
        },
        prediction=i % 2,
        prediction_proba=[0.3, 0.7] if i % 2 else [0.8, 0.2],
    )

# 6. Check drift status
status = client.get_drift_status(model.id)
print(f"Drift Status: {status['status']}")
print(f"Overall Score: {status['overall_score']:.4f}")

# 7. Get detailed report
report = client.trigger_drift_check(model.id)
print(f"\nDrifted Features: {report.drifted_features}")
for result in report.feature_results:
    print(f"  {result.feature_name}: {result.drift_score:.4f} ({result.status.value})")
```

## Using the Decorator

```python
"""Example: Automatic prediction logging with decorator."""

from sentinel.sdk import SentinelClient, monitor_prediction, set_global_client

# Setup client
client = SentinelClient("http://localhost:8000")
set_global_client(client)

# Assume model is already registered
MODEL_ID = "your-model-id"

# Define feature extractor
def extract_features(user_data: dict, **kwargs) -> dict:
    """Extract relevant features from input."""
    return {
        "age": user_data["age"],
        "income": user_data["annual_income"],
        "occupation": user_data["job_title"],
    }

# Decorated prediction function
@monitor_prediction(
    model_id=MODEL_ID,
    feature_extractor=extract_features,
    log_errors=True,
)
def predict_loan_approval(user_data: dict) -> int:
    """Your actual prediction logic."""
    # Simplified example
    if user_data["annual_income"] > 50000 and user_data["age"] > 25:
        return 1  # Approved
    return 0  # Rejected


# Use in production
result = predict_loan_approval({
    "age": 32,
    "annual_income": 65000,
    "job_title": "engineer",
    "other_field": "ignored",
})
print(f"Prediction: {'Approved' if result else 'Rejected'}")
```

## MonitoredModel Wrapper

```python
"""Example: Wrapping a scikit-learn model."""

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sentinel.sdk import SentinelClient, MonitoredModel

# Train your model
X_train = np.random.randn(1000, 3)
y_train = (X_train[:, 0] + X_train[:, 1] > 0).astype(int)

sklearn_model = RandomForestClassifier(n_estimators=10)
sklearn_model.fit(X_train, y_train)

# Setup Sentinel
client = SentinelClient("http://localhost:8000")

# Wrap with monitoring
monitored = MonitoredModel(
    model=sklearn_model,
    model_id="your-model-id",
    client=client,
    predict_method="predict",
    proba_method="predict_proba",
    feature_names=["feature_1", "feature_2", "feature_3"],
)

# Make predictions (automatically logged)
X_new = np.array([[0.5, -0.3, 0.8]])
prediction = monitored.predict(X_new)
print(f"Prediction: {prediction}")
```

## Batch Processing

```python
"""Example: Batch prediction logging for offline processing."""

from datetime import datetime, timedelta
from sentinel.sdk import SentinelClient

client = SentinelClient("http://localhost:8000")
MODEL_ID = "your-model-id"

# Simulated batch results
batch_predictions = []
base_time = datetime.utcnow() - timedelta(hours=1)

for i in range(1000):
    batch_predictions.append({
        "model_id": MODEL_ID,
        "features": {
            "feature_a": float(i % 100),
            "feature_b": float(i * 0.1),
        },
        "prediction": i % 3,
        "prediction_proba": [0.2, 0.5, 0.3],
        "timestamp": (base_time + timedelta(seconds=i)).isoformat(),
    })

# Log in batches
BATCH_SIZE = 100
for i in range(0, len(batch_predictions), BATCH_SIZE):
    batch = batch_predictions[i:i + BATCH_SIZE]
    count = client.log_predictions_batch(batch)
    print(f"Logged batch {i // BATCH_SIZE + 1}: {count} predictions")
```

## Checking Multiple Models

```python
"""Example: Monitor multiple models at once."""

from sentinel.sdk import SentinelClient

client = SentinelClient("http://localhost:8000")

# Get all models
models, _ = client.list_models()

print("Model Status Dashboard")
print("-" * 60)

for model in models:
    try:
        status = client.get_drift_status(model.id)
        drift_emoji = {
            "no_drift": "✅",
            "warning": "⚠️",
            "critical": "🚨",
        }.get(status["status"], "❓")

        print(f"{drift_emoji} {model.name} (v{model.version})")
        print(f"   Status: {status['status']}")
        print(f"   Score: {status['overall_score']:.4f}")
        print()
    except Exception as e:
        print(f"❌ {model.name}: Error - {e}")
```

## Setting Up Alerts

```python
"""Example: Configure alert channels."""

from sentinel.alerts.slack import SlackChannel
from sentinel.alerts.email import EmailChannel
from sentinel.alerts.manager import AlertManager
from sentinel.storage.sqlite import SQLiteStorage

async def setup_alerting():
    # Initialize storage
    storage = SQLiteStorage("sentinel.db")
    await storage.initialize()

    # Create alert manager
    manager = AlertManager(
        storage=storage,
        deduplication_window_minutes=60,
        max_alerts_per_hour=10,
    )

    # Configure Slack
    slack = SlackChannel(
        webhook_url="https://hooks.slack.com/services/...",
        channel="#ml-alerts",
    )
    manager.register_channel("slack", slack)

    # Configure Email
    email = EmailChannel(
        smtp_host="smtp.gmail.com",
        smtp_port=587,
        username="alerts@example.com",
        password="app-password",
        to_emails=["team@example.com"],
    )
    manager.register_channel("email", email)

    # Test channels
    results = await manager.test_all_channels()
    print(f"Channel test results: {results}")

    # Set model channels
    manager.set_model_channels(
        model_id="critical-model-id",
        channel_names=["slack", "email"],
    )

    return manager
```

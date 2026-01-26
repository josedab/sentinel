---
sidebar_position: 1
title: scikit-learn Integration
description: Monitor scikit-learn models with Sentinel.
---

# scikit-learn Integration

This guide shows how to integrate Sentinel with scikit-learn models.

## Basic Setup

```python
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder

from sentinel.sdk import SentinelClient
from sentinel.core.models import Feature
from sentinel.core.types import DataType

# Initialize Sentinel client
client = SentinelClient("http://localhost:8000")

# Load your data
df = pd.read_csv("customer_data.csv")
```

## Register Model with Feature Definitions

```python
# Define features that match your model inputs
features = [
    Feature(name="age", data_type=DataType.NUMERIC),
    Feature(name="income", data_type=DataType.NUMERIC),
    Feature(name="tenure_months", data_type=DataType.NUMERIC),
    Feature(name="contract_type", data_type=DataType.CATEGORICAL),
]

# Register with Sentinel
model = client.register_model(
    name="customer-churn-classifier",
    version="1.0.0",
    features=features,
    prediction_type="classification",
    description="Random Forest classifier for customer churn prediction",
)

print(f"Registered model: {model.id}")
```

## Set Reference Data from Training Set

```python
# Prepare training data
X = df[["age", "income", "tenure_months", "contract_type"]]
y = df["churned"]

# Encode categoricals for sklearn
le = LabelEncoder()
X_encoded = X.copy()
X_encoded["contract_type"] = le.fit_transform(X["contract_type"])

# Split data
X_train, X_test, y_train, y_test = train_test_split(
    X_encoded, y, test_size=0.2, random_state=42
)

# Train model
clf = RandomForestClassifier(n_estimators=100, random_state=42)
clf.fit(X_train, y_train)

# Compute reference statistics from training data
def compute_numeric_stats(series: pd.Series) -> dict:
    return {
        "mean": float(series.mean()),
        "std": float(series.std()),
        "min": float(series.min()),
        "max": float(series.max()),
        "median": float(series.median()),
        "percentiles": {
            "25": float(series.quantile(0.25)),
            "50": float(series.quantile(0.50)),
            "75": float(series.quantile(0.75)),
        },
    }

def compute_categorical_stats(series: pd.Series) -> dict:
    value_counts = series.value_counts()
    return {
        "categories": value_counts.index.tolist(),
        "counts": value_counts.values.tolist(),
    }

# Use original (non-encoded) data for reference
X_train_original = X.iloc[X_train.index]

reference_stats = {
    "age": compute_numeric_stats(X_train_original["age"]),
    "income": compute_numeric_stats(X_train_original["income"]),
    "tenure_months": compute_numeric_stats(X_train_original["tenure_months"]),
    "contract_type": compute_categorical_stats(X_train_original["contract_type"]),
}

# Set reference data
client.set_reference_data(
    model_id=model.id,
    feature_statistics=reference_stats,
    n_samples=len(X_train),
)
```

## Log Predictions in Production

### Option 1: Manual Logging

```python
def predict_and_log(features_dict: dict) -> dict:
    """Make prediction and log to Sentinel."""
    # Prepare for sklearn
    X_pred = pd.DataFrame([features_dict])
    X_pred_encoded = X_pred.copy()
    X_pred_encoded["contract_type"] = le.transform(X_pred["contract_type"])

    # Get prediction
    prediction = clf.predict(X_pred_encoded)[0]
    probabilities = clf.predict_proba(X_pred_encoded)[0].tolist()

    # Log to Sentinel (use original features, not encoded)
    client.log_prediction(
        model_id=model.id,
        features=features_dict,
        prediction=int(prediction),
        prediction_proba=probabilities,
    )

    return {
        "prediction": int(prediction),
        "probability": probabilities[1],
        "label": "churn" if prediction == 1 else "retain",
    }

# Use it
result = predict_and_log({
    "age": 35,
    "income": 65000,
    "tenure_months": 24,
    "contract_type": "month-to-month",
})
```

### Option 2: Using Decorator

```python
from sentinel.sdk import monitor_prediction, set_global_client

set_global_client(client)

@monitor_prediction(model_id=model.id)
def predict(features: dict) -> int:
    X_pred = pd.DataFrame([features])
    X_pred["contract_type"] = le.transform(X_pred["contract_type"])
    return int(clf.predict(X_pred)[0])
```

### Option 3: Batch Predictions

```python
def predict_batch(features_list: list[dict]) -> list[dict]:
    """Batch prediction with logging."""
    # Prepare data
    X_pred = pd.DataFrame(features_list)
    X_pred_encoded = X_pred.copy()
    X_pred_encoded["contract_type"] = le.transform(X_pred["contract_type"])

    # Get predictions
    predictions = clf.predict(X_pred_encoded)
    probabilities = clf.predict_proba(X_pred_encoded)

    # Prepare for Sentinel
    sentinel_predictions = [
        {
            "features": features,
            "prediction": int(pred),
            "prediction_proba": proba.tolist(),
        }
        for features, pred, proba in zip(features_list, predictions, probabilities)
    ]

    # Batch log
    client.log_predictions_batch(
        model_id=model.id,
        predictions=sentinel_predictions,
    )

    return [
        {"prediction": int(p), "probability": float(prob[1])}
        for p, prob in zip(predictions, probabilities)
    ]
```

## Pipeline Integration

For sklearn pipelines:

```python
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.compose import ColumnTransformer

# Define preprocessing
numeric_features = ["age", "income", "tenure_months"]
categorical_features = ["contract_type"]

preprocessor = ColumnTransformer(
    transformers=[
        ("num", StandardScaler(), numeric_features),
        ("cat", OneHotEncoder(handle_unknown="ignore"), categorical_features),
    ]
)

# Create pipeline
pipeline = Pipeline([
    ("preprocessor", preprocessor),
    ("classifier", RandomForestClassifier()),
])

# Train
pipeline.fit(X_train, y_train)

# Predict with Sentinel logging
def pipeline_predict(features: dict) -> dict:
    X = pd.DataFrame([features])
    prediction = pipeline.predict(X)[0]
    proba = pipeline.predict_proba(X)[0].tolist()

    # Log original features (pre-transformation)
    client.log_prediction(
        model_id=model.id,
        features=features,
        prediction=int(prediction),
        prediction_proba=proba,
    )

    return {"prediction": int(prediction), "probability": proba[1]}
```

## Monitoring Drift

```python
# Check drift status
status = client.get_drift_status(model.id)
print(f"Status: {status['status']}")
print(f"Score: {status['overall_score']:.4f}")

# Get detailed report
report = client.trigger_drift_check(model.id)

print("\nFeature Drift:")
for feature in report.feature_results:
    status_emoji = "🔴" if feature.status == "critical" else "🟡" if feature.status == "warning" else "🟢"
    print(f"  {status_emoji} {feature.feature_name}: {feature.drift_score:.4f}")

# Check if retraining needed
if report.overall_status == "critical":
    print("\n⚠️ Significant drift detected. Consider retraining.")
```

## Complete Example

```python
"""Complete sklearn + Sentinel integration example."""

import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder

from sentinel.sdk import SentinelClient, monitor_prediction, set_global_client
from sentinel.core.models import Feature
from sentinel.core.types import DataType


def main():
    # Setup
    client = SentinelClient("http://localhost:8000")
    set_global_client(client)

    # Load data
    df = pd.read_csv("customer_data.csv")
    X = df[["age", "income", "tenure_months", "contract_type"]]
    y = df["churned"]

    # Encode and split
    le = LabelEncoder()
    X_encoded = X.copy()
    X_encoded["contract_type"] = le.fit_transform(X["contract_type"])
    X_train, X_test, y_train, y_test = train_test_split(X_encoded, y, test_size=0.2)

    # Train
    clf = RandomForestClassifier(n_estimators=100)
    clf.fit(X_train, y_train)

    # Register with Sentinel
    model = client.register_model(
        name="churn-classifier",
        version="1.0.0",
        features=[
            Feature(name="age", data_type=DataType.NUMERIC),
            Feature(name="income", data_type=DataType.NUMERIC),
            Feature(name="tenure_months", data_type=DataType.NUMERIC),
            Feature(name="contract_type", data_type=DataType.CATEGORICAL),
        ],
    )

    # Set reference
    X_train_orig = X.iloc[X_train.index]
    client.set_reference_data(
        model_id=model.id,
        feature_statistics={
            "age": {"mean": float(X_train_orig["age"].mean()), "std": float(X_train_orig["age"].std())},
            "income": {"mean": float(X_train_orig["income"].mean()), "std": float(X_train_orig["income"].std())},
            "tenure_months": {"mean": float(X_train_orig["tenure_months"].mean()), "std": float(X_train_orig["tenure_months"].std())},
            "contract_type": {
                "categories": X_train_orig["contract_type"].value_counts().index.tolist(),
                "counts": X_train_orig["contract_type"].value_counts().values.tolist(),
            },
        },
        n_samples=len(X_train),
    )

    # Predict with monitoring
    @monitor_prediction(model_id=model.id)
    def predict(features: dict) -> int:
        X_pred = pd.DataFrame([features])
        X_pred["contract_type"] = le.transform(X_pred["contract_type"])
        return int(clf.predict(X_pred)[0])

    # Test
    result = predict({
        "age": 35,
        "income": 65000,
        "tenure_months": 12,
        "contract_type": "month-to-month",
    })
    print(f"Prediction: {result}")

    # Check drift
    status = client.get_drift_status(model.id)
    print(f"Drift status: {status['status']}")


if __name__ == "__main__":
    main()
```

## SklearnMonitor Class

For more control over monitoring, use the `SklearnMonitor` class directly:

```python
from sentinel.integrations.sklearn import SklearnMonitor

# Create monitor
monitor = SklearnMonitor(
    model_id="my-classifier",
    sentinel_client=client,
    feature_names=["age", "income", "tenure_months", "contract_type"],
    track_probabilities=True,
    sample_rate=0.1,  # Log 10% of predictions
    batch_size=100,   # Buffer size before sending
)

# Track individual predictions
monitor.track_prediction(
    X=X_single,
    prediction=prediction,
    probabilities=probabilities,
    metadata={"request_id": "req-123"},
)

# Get monitoring statistics
stats = monitor.get_stats()
print(f"Total predictions: {stats['total_predictions']}")
print(f"Tracked: {stats['tracked_predictions']}")

# Manually flush buffered predictions
monitor.flush()
```

### Configuration Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `model_id` | str | required | Model identifier in Sentinel |
| `sentinel_client` | SentinelClient | None | Sentinel SDK client |
| `feature_names` | list[str] | None | Names for feature columns |
| `track_probabilities` | bool | True | Track class probabilities |
| `sample_rate` | float | 1.0 | Fraction of predictions to track (0-1) |
| `batch_size` | int | 100 | Batch size for sending to Sentinel |

### Set Reference Data

Set reference data from training set for drift detection:

```python
# Set reference data from training set
monitor.set_reference_data(X_train, y_train)
```

## SklearnModelWrapper

Wrap any sklearn model for automatic prediction tracking:

```python
from sentinel.integrations.sklearn import SklearnMonitor, SklearnModelWrapper

# Create monitor
monitor = SklearnMonitor(
    model_id="churn-classifier",
    sentinel_client=client,
    feature_names=["age", "income", "score"],
)

# Wrap the model
wrapped = SklearnModelWrapper(clf, monitor)

# Or use monitor.wrap() shorthand
wrapped = monitor.wrap(clf)

# Use like normal sklearn model
predictions = wrapped.predict(X_test)        # Automatically tracked
probabilities = wrapped.predict_proba(X_test)  # Automatically tracked

# Can also fit and automatically set reference data
wrapped = monitor.wrap(RandomForestClassifier())
wrapped.fit(X_train, y_train)  # Trains and sets reference data
```

### Wrapper Methods

The wrapper delegates all methods to the underlying model but intercepts:

- `predict()` - Makes prediction and tracks with probabilities (if available)
- `predict_proba()` - Makes probability prediction and tracks
- `fit()` - Fits model and automatically sets reference data

## monitor_sklearn_model Decorator

Use the decorator to automatically wrap model creation:

```python
from sentinel.integrations.sklearn import monitor_sklearn_model

# Decorate a model factory function
@monitor_sklearn_model(
    model_id="churn-classifier",
    sentinel_client=client,
    feature_names=["age", "income", "score"],
    sample_rate=1.0,
)
def create_classifier():
    clf = RandomForestClassifier(n_estimators=100)
    clf.fit(X_train, y_train)
    return clf

# Returns wrapped model with monitoring
model = create_classifier()
predictions = model.predict(X_test)  # Automatically tracked
```

You can also decorate a model directly:

```python
# Train model first
clf = RandomForestClassifier().fit(X_train, y_train)

# Apply decorator to wrap it
@monitor_sklearn_model("my-model", client)
def get_model():
    return clf

wrapped = get_model()
```

## Sampling Strategies

For high-volume systems, use sampling to reduce overhead:

```python
# Sample 10% of predictions
monitor = SklearnMonitor(
    model_id="high-volume-model",
    sentinel_client=client,
    sample_rate=0.1,
)

# Track all predictions - only 10% will be logged
for features in production_requests:
    pred = clf.predict([features])
    monitor.track_prediction([features], pred)
```

## PredictionRecord

Each tracked prediction creates a `PredictionRecord`:

```python
from sentinel.integrations.sklearn import PredictionRecord

# Returned when tracking
record = monitor.track_prediction(X, prediction)

if record:  # None if sampled out
    print(f"Prediction ID: {record.prediction_id}")
    print(f"Model ID: {record.model_id}")
    print(f"Features: {record.features}")
    print(f"Prediction: {record.prediction}")
    print(f"Timestamp: {record.timestamp}")
    print(f"Probabilities: {record.probabilities}")
```

## Next Steps

- [PyTorch Integration](/docs/guides/pytorch-integration) - Monitor deep learning models
- [MLflow Integration](/docs/guides/mlflow-integration) - Connect to MLflow
- [Alerting Setup](/docs/guides/alerting-setup) - Configure notifications

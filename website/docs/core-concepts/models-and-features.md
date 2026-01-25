---
sidebar_position: 2
title: Models and Features
description: How to define and register models with their features in Sentinel.
---

# Models and Features

Sentinel organizes monitoring around **models** and their **features**. Understanding this structure is key to effective drift detection.

## Model Registration

A model in Sentinel represents an ML model you want to monitor:

```python
from sentinel.sdk import SentinelClient
from sentinel.core.models import Feature
from sentinel.core.types import DataType

client = SentinelClient("http://localhost:8000")

model = client.register_model(
    name="fraud-detector",
    version="1.0.0",
    features=[
        Feature(name="amount", data_type=DataType.NUMERIC),
        Feature(name="category", data_type=DataType.CATEGORICAL),
    ],
    prediction_type="classification",
    description="Credit card fraud detection model",
)
```

### Model Properties

| Property | Type | Description |
|----------|------|-------------|
| `name` | string | Human-readable model name |
| `version` | string | Model version (e.g., "1.0.0", "v2") |
| `features` | list[Feature] | Input features to monitor |
| `prediction_type` | string | "classification" or "regression" |
| `description` | string | Optional description |

## Feature Definition

Features describe the inputs to your model:

```python
Feature(
    name="transaction_amount",
    data_type=DataType.NUMERIC,
    description="Transaction amount in USD",
)
```

### Data Types

| Type | Use For | Example Values |
|------|---------|----------------|
| `DataType.NUMERIC` | Continuous numbers | 45.5, 1000, -3.14 |
| `DataType.CATEGORICAL` | Discrete categories | "red", "blue", "A", "B" |
| `DataType.BOOLEAN` | True/False values | True, False |

### Type Inference

If you don't specify `data_type`, Sentinel infers it from your data:

```python
# Type is inferred from logged predictions
client.log_prediction(
    model_id=model.id,
    features={
        "age": 35,           # Inferred as NUMERIC
        "category": "A",     # Inferred as CATEGORICAL
        "is_premium": True,  # Inferred as BOOLEAN
    },
    prediction=1,
)
```

:::tip
Explicit type specification is recommended for production systems to avoid inference errors.
:::

## Model Versioning

Track different model versions separately:

```python
# Version 1.0
model_v1 = client.register_model(
    name="fraud-detector",
    version="1.0.0",
    features=[...],
)

# Version 2.0 with new features
model_v2 = client.register_model(
    name="fraud-detector",
    version="2.0.0",
    features=[
        Feature(name="amount", data_type=DataType.NUMERIC),
        Feature(name="category", data_type=DataType.CATEGORICAL),
        Feature(name="device_fingerprint", data_type=DataType.CATEGORICAL),  # New
    ],
)
```

Each version:
- Has its own model ID
- Maintains separate reference data
- Tracks drift independently

## Updating Models

Update model properties without re-registering:

```python
# Update description
client.update_model(
    model_id=model.id,
    description="Updated fraud detection model with new threshold",
)

# Update alert configuration
client.update_model(
    model_id=model.id,
    alert_on_warning=True,
    alert_on_critical=True,
)
```

## Listing Models

Query your registered models:

```python
# List all models
models = client.list_models()
for model in models:
    print(f"{model.name} v{model.version}: {model.id}")

# Get a specific model
model = client.get_model(model_id)
print(f"Features: {[f.name for f in model.features]}")
```

## Deleting Models

Remove models you no longer need:

```python
# Delete a model (also removes predictions and drift history)
client.delete_model(model_id)
```

:::warning
Deletion is permanent and removes all associated data including predictions and drift reports.
:::

## Feature Importance

Mark which features are most important for monitoring:

```python
# When registering
model = client.register_model(
    name="recommender",
    features=[
        Feature(
            name="user_embedding",
            data_type=DataType.NUMERIC,
            importance="high",  # Will be prioritized in alerts
        ),
        Feature(
            name="timestamp_hour",
            data_type=DataType.NUMERIC,
            importance="low",   # Expected to vary
        ),
    ],
)
```

High-importance features:
- Trigger alerts at lower thresholds
- Are highlighted in the dashboard
- Appear first in reports

## Best Practices

### 1. Use Descriptive Names

```python
# Good
Feature(name="transaction_amount_usd", ...)
Feature(name="merchant_category_code", ...)

# Avoid
Feature(name="f1", ...)
Feature(name="col_3", ...)
```

### 2. Version Thoughtfully

```python
# Semantic versioning recommended
"1.0.0"  # Initial release
"1.1.0"  # Minor update (new feature)
"2.0.0"  # Major change (breaking)
```

### 3. Document Features

```python
Feature(
    name="ltv_30d",
    data_type=DataType.NUMERIC,
    description="Customer lifetime value over last 30 days in USD",
)
```

### 4. Group Related Models

Use consistent naming conventions:

```python
# Good: Clear hierarchy
"fraud-detector"
"fraud-detector-v2"
"fraud-detector-realtime"

# Or with prefixes
"payment/fraud-detector"
"payment/risk-scorer"
```

## Next Steps

- [Reference Data](/docs/core-concepts/reference-data) - Set up baseline distributions
- [Monitoring Workflow](/docs/core-concepts/monitoring-workflow) - End-to-end monitoring
- [Python SDK](/docs/sdks/python) - Full SDK reference

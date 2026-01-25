---
sidebar_position: 3
title: Reference Data
description: Setting up baseline distributions for drift detection.
---

# Reference Data

Reference data establishes the baseline distribution against which Sentinel detects drift. It typically represents your model's training or validation data.

## Why Reference Data Matters

```
Reference Distribution        Current Production Data
(Training Data)               (What model sees now)
       │                              │
       ▼                              ▼
   ┌───────┐                     ┌───────┐
   │       │                     │       │  ← Is this different
   │   μ   │         vs          │   μ'  │     enough to matter?
   │       │                     │       │
   └───────┘                     └───────┘
```

Without reference data, Sentinel cannot determine if current data has drifted—it needs a baseline to compare against.

## Setting Reference Data

### From Statistics

Provide pre-computed statistics from your training data:

```python
client.set_reference_data(
    model_id=model.id,
    feature_statistics={
        "age": {
            "mean": 35.5,
            "std": 12.3,
            "min": 18,
            "max": 80,
            "median": 34,
            "percentiles": {
                "25": 28,
                "50": 34,
                "75": 43,
            }
        },
        "income": {
            "mean": 55000,
            "std": 25000,
            "min": 15000,
            "max": 500000,
        },
        "category": {
            "categories": ["A", "B", "C"],
            "counts": [400, 350, 250],
            "proportions": [0.4, 0.35, 0.25],
        },
    },
    n_samples=1000,
)
```

### From Raw Data

Compute statistics from a pandas DataFrame:

```python
import pandas as pd

# Your training data
df_train = pd.read_csv("training_data.csv")

# Set reference from raw data
client.set_reference_data_from_dataframe(
    model_id=model.id,
    dataframe=df_train,
    feature_columns=["age", "income", "category"],
)
```

### From scikit-learn

Extract from a fitted model:

```python
from sklearn.ensemble import RandomForestClassifier

# Your trained model
model = RandomForestClassifier()
model.fit(X_train, y_train)

# Set reference from training data
client.set_reference_data_from_array(
    model_id=sentinel_model.id,
    data=X_train,
    feature_names=["age", "income", "category"],
)
```

## Statistics Format

### Numeric Features

```python
{
    "feature_name": {
        # Required
        "mean": 35.5,
        "std": 12.3,

        # Optional but recommended
        "min": 18,
        "max": 80,
        "median": 34,
        "count": 1000,

        # For advanced analysis
        "percentiles": {
            "5": 20,
            "25": 28,
            "50": 34,
            "75": 43,
            "95": 58,
        },

        # For binned methods (PSI)
        "histogram": {
            "bins": [18, 30, 40, 50, 60, 80],
            "counts": [150, 350, 250, 150, 100],
        },
    }
}
```

### Categorical Features

```python
{
    "category": {
        # Required
        "categories": ["A", "B", "C", "D"],
        "counts": [400, 300, 200, 100],

        # Optional (computed from counts if not provided)
        "proportions": [0.4, 0.3, 0.2, 0.1],

        # Metadata
        "n_unique": 4,
        "mode": "A",
    }
}
```

## Updating Reference Data

Reference data can be updated as your model evolves:

```python
# After retraining
client.set_reference_data(
    model_id=model.id,
    feature_statistics=new_statistics,
    n_samples=new_sample_count,
)
```

:::tip
Consider storing reference data in version control or a data store so you can roll back if needed.
:::

## Checking Reference Data

View current reference data for a model:

```python
ref_data = client.get_reference_data(model.id)

print(f"Sample count: {ref_data.n_samples}")
print(f"Created at: {ref_data.created_at}")

for feature, stats in ref_data.feature_statistics.items():
    print(f"\n{feature}:")
    if "mean" in stats:
        print(f"  Mean: {stats['mean']:.2f}")
        print(f"  Std: {stats['std']:.2f}")
    else:
        print(f"  Categories: {stats['categories']}")
```

## Best Practices

### 1. Use Representative Data

Reference data should represent "normal" model behavior:

```python
# Good: Data from stable production period
# Good: Validation set from training
# Avoid: Data from anomalous periods
# Avoid: Very old historical data
```

### 2. Include Enough Samples

More samples = more stable reference:

```python
# Minimum: 500 samples
# Recommended: 1000-5000 samples
# Ideal: 10000+ samples
```

### 3. Handle Seasonality

Update reference data to account for seasonal patterns:

```python
# Option 1: Use same period from previous year
client.set_reference_data(
    model_id=model.id,
    feature_statistics=last_year_same_month_stats,
)

# Option 2: Use rolling window
client.set_reference_data(
    model_id=model.id,
    feature_statistics=last_30_days_stats,
)
```

### 4. Document Your Reference

Track what data was used:

```python
client.set_reference_data(
    model_id=model.id,
    feature_statistics=stats,
    n_samples=10000,
    metadata={
        "source": "training_data_v3.parquet",
        "date_range": "2024-01-01 to 2024-06-30",
        "filters": "active_users_only",
    },
)
```

### 5. Validate Before Setting

Check your statistics make sense:

```python
def validate_stats(stats: dict) -> bool:
    for feature, values in stats.items():
        if "mean" in values:
            # Numeric validation
            assert values["std"] >= 0, f"{feature}: std must be non-negative"
            assert values["min"] <= values["max"], f"{feature}: min > max"
        else:
            # Categorical validation
            assert len(values["categories"]) > 0, f"{feature}: no categories"
            assert sum(values["counts"]) > 0, f"{feature}: no samples"
    return True
```

## Troubleshooting

### "Reference data not found"

Ensure reference data is set before checking drift:

```python
try:
    status = client.get_drift_status(model.id)
except ReferenceDataNotFoundError:
    print("Need to set reference data first!")
    client.set_reference_data(model.id, stats, n_samples)
```

### "Insufficient samples in reference"

Reference data needs enough samples:

```python
# Check current sample count
ref_data = client.get_reference_data(model.id)
if ref_data.n_samples < 500:
    print(f"Only {ref_data.n_samples} samples. Consider adding more.")
```

### "Feature mismatch"

Reference features must match model features:

```python
model = client.get_model(model_id)
model_features = {f.name for f in model.features}

ref_data = client.get_reference_data(model_id)
ref_features = set(ref_data.feature_statistics.keys())

missing = model_features - ref_features
extra = ref_features - model_features

if missing:
    print(f"Missing reference for: {missing}")
if extra:
    print(f"Extra reference for: {extra}")
```

## Next Steps

- [Monitoring Workflow](/docs/core-concepts/monitoring-workflow) - Complete monitoring setup
- [Drift Detection](/docs/core-concepts/drift-detection) - Algorithm details
- [Python SDK](/docs/sdks/python) - Full SDK reference

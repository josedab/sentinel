# Core Concepts

Understanding the core concepts of Sentinel will help you effectively monitor your ML models in production.

## What is Data Drift?

Data drift occurs when the statistical properties of production data differ significantly from the training data. This can cause model performance to degrade over time.

### Types of Drift

| Type | Description | Example |
|------|-------------|---------|
| **Feature Drift** | Input feature distributions change | User age distribution shifts from 25-35 to 40-50 |
| **Prediction Drift** | Model output distribution changes | Classification ratios shift from 60/40 to 80/20 |
| **Concept Drift** | Relationship between features and target changes | Economic conditions change user behavior |

## Drift Detection Pipeline

```
Reference Data → Current Data → Statistical Test → Drift Score → Status
      ↑              ↑                ↑               ↑           ↑
 Training set   Production      KS/PSI/Chi²      0.0-1.0    OK/Warning/Critical
```

## Reference Data

Reference data establishes the baseline distribution that production data is compared against. This is typically:

- A sample from your training dataset
- A validation dataset
- Data from a known "good" period

```python
# Set reference from statistics
client.set_reference_data(
    model_id=model.id,
    feature_statistics={
        "age": {"mean": 35, "std": 12, "min": 18, "max": 80},
    },
    n_samples=10000,
)
```

## Drift Scores and Thresholds

Drift scores are normalized values (typically 0-1) where:

- **0.0**: No drift detected
- **< 0.1**: No significant drift (default)
- **0.1 - 0.2**: Warning level drift
- **> 0.2**: Critical drift

```python
# Custom thresholds per model
model = client.register_model(
    name="sensitive-model",
    warning_threshold=0.05,   # More sensitive
    critical_threshold=0.1,
)
```

## Monitoring Workflow

### 1. Register Your Model

Define the features and their types:

```python
model = client.register_model(
    name="fraud-detector",
    features=[
        Feature(name="amount", data_type=DataType.NUMERIC),
        Feature(name="merchant_type", data_type=DataType.CATEGORICAL),
    ],
)
```

### 2. Set Reference Distribution

Provide baseline statistics:

```python
client.set_reference_data(
    model_id=model.id,
    feature_statistics=training_stats,
    n_samples=len(training_data),
)
```

### 3. Log Predictions

Send production data to Sentinel:

```python
client.log_prediction(
    model_id=model.id,
    features=input_features,
    prediction=model_output,
)
```

### 4. Monitor and Alert

Sentinel automatically:

- Runs periodic drift checks (configurable interval)
- Calculates drift scores for each feature
- Sends alerts when thresholds are exceeded

## Feature Types

Sentinel handles different feature types appropriately:

| Type | Detection Method | Example Values |
|------|------------------|----------------|
| **Numeric** | KS Test, PSI | 1.5, 42, -3.14 |
| **Categorical** | Chi-Square, PSI | "A", "B", "C" |
| **Boolean** | Chi-Square | true, false |

Sentinel automatically infers feature types, but you can specify them explicitly:

```python
Feature(name="age", data_type=DataType.NUMERIC)
Feature(name="category", data_type=DataType.CATEGORICAL)
```

## Alert Severity Levels

| Level | Meaning | Typical Action |
|-------|---------|----------------|
| **Info** | No drift detected | No action needed |
| **Warning** | Moderate drift | Investigate, monitor closely |
| **Critical** | Significant drift | Immediate investigation, possible retraining |

## Next Steps

- [Drift Detection Algorithms](drift-detection.md) - Deep dive into detection methods
- [Alerting Setup](alerting.md) - Configure notifications
- [Dashboard Guide](dashboard.md) - Visualize drift patterns

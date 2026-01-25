---
sidebar_position: 1
title: Drift Detection
description: Understanding data drift and the statistical methods Sentinel uses to detect it.
---

# Drift Detection

Data drift is one of the primary reasons ML models degrade in production. Understanding drift and how to detect it is essential for maintaining model performance.

## What is Data Drift?

**Data drift** occurs when the statistical properties of your model's input data change over time. The data your model sees in production inevitably differs from the data it was trained on.

```
Training Data Distribution    Production Data Distribution
        ┌─────┐                       ┌─────┐
        │     │                       │     │
      ┌─┘     └─┐                   ┌─┘     └─┐
    ┌─┘         └─┐               ┌─┘         └─┐
  ┌─┘             └─┐           ┌─┘             └───┐
──┘                 └───────   ─┘                   └──
       (μ = 50)                      (μ = 75)  ← DRIFT
```

### Types of Drift

| Type | Description | Example |
|------|-------------|---------|
| **Data Drift** | Input feature distributions change | Customer age distribution shifts older |
| **Concept Drift** | Relationship between inputs and outputs changes | What defines "fraud" changes |
| **Prediction Drift** | Model output distribution changes | More predictions in certain classes |

Sentinel primarily detects **data drift** at the feature level.

## Why Drift Matters

When drift occurs, your model may:

- **Make incorrect predictions** because it's seeing unfamiliar patterns
- **Show degraded accuracy** without any code changes
- **Behave unpredictably** on edge cases from new distributions

Catching drift early allows you to:
- Retrain your model with recent data
- Investigate upstream data pipeline issues
- Validate that business conditions haven't changed

## Drift Detection Algorithms

Sentinel supports multiple statistical tests, each optimized for different scenarios.

### Kolmogorov-Smirnov Test (KS Test)

Best for **continuous numeric features**. Measures the maximum distance between two cumulative distribution functions (CDFs).

```python
from sentinel.drift import KSTestDetector

detector = KSTestDetector(significance_level=0.05)
result = detector.detect(reference_data, current_data, "feature_name")

print(f"KS Statistic: {result.drift_score}")
print(f"P-value: {result.p_value}")
print(f"Drift Detected: {result.drift_detected}")
```

**Interpretation:**
- KS statistic ranges from 0 to 1
- Higher values indicate greater distribution difference
- P-value < 0.05 typically indicates significant drift

**Pros:**
- Non-parametric (makes no distribution assumptions)
- Sensitive to changes in distribution shape
- Well-understood statistical properties

**Cons:**
- Less sensitive to tail changes
- Can be noisy with small sample sizes

### Population Stability Index (PSI)

Industry standard for **credit scoring and finance**. Compares binned distributions.

```python
from sentinel.drift import PSIDetector

detector = PSIDetector(n_bins=10)
result = detector.detect(reference_data, current_data, "feature_name")
```

**Interpretation:**
| PSI Value | Interpretation |
|-----------|----------------|
| < 0.1 | No significant change |
| 0.1 - 0.2 | Moderate change (monitor) |
| > 0.2 | Significant change (action needed) |

**Pros:**
- Intuitive threshold interpretation
- Works for both numeric and categorical
- Industry-accepted standard

**Cons:**
- Requires binning (loses some information)
- Sensitive to bin count selection

### Jensen-Shannon Divergence

**Symmetric, bounded measure** derived from KL divergence. Works for both numeric and categorical data.

```python
from sentinel.drift import JSDivergenceDetector

detector = JSDivergenceDetector()
result = detector.detect(reference_data, current_data, "feature_name")
```

**Interpretation:**
- Ranges from 0 (identical) to 1 (maximally different)
- ~0.05 typically indicates drift worth investigating

**Pros:**
- Bounded and symmetric
- Works for all feature types
- Mathematically elegant

**Cons:**
- Less intuitive than PSI
- No established industry thresholds

### Chi-Square Test

Specifically designed for **categorical features**.

```python
from sentinel.drift import ChiSquareDetector

detector = ChiSquareDetector(significance_level=0.05)
result = detector.detect(reference_data, current_data, "category_feature")
```

**Interpretation:**
- Tests if observed frequencies differ from expected
- P-value < 0.05 indicates significant change

## Unified Drift Detector

Sentinel's `UnifiedDriftDetector` automatically selects the appropriate algorithm:

```python
from sentinel.drift import UnifiedDriftDetector
from sentinel.core.types import DataType

detector = UnifiedDriftDetector(
    numeric_method="ks_test",      # or "psi", "js_divergence"
    categorical_method="chi_square",  # or "psi", "js_divergence"
    warning_threshold=0.1,
    critical_threshold=0.2,
)

# Automatically uses KS test for numeric
result = detector.detect(
    reference_data,
    current_data,
    feature_name="age",
    data_type=DataType.NUMERIC,
)

# Automatically uses Chi-Square for categorical
result = detector.detect(
    reference_data,
    current_data,
    feature_name="category",
    data_type=DataType.CATEGORICAL,
)
```

## Drift Score vs. Drift Status

Sentinel converts raw statistical scores into actionable statuses:

| Status | Meaning | Default Threshold |
|--------|---------|-------------------|
| `no_drift` | Distribution is stable | score < 0.1 |
| `warning` | Moderate change detected | 0.1 ≤ score < 0.2 |
| `critical` | Significant change detected | score ≥ 0.2 |
| `unknown` | Unable to compute (insufficient data) | - |

## Best Practices

### 1. Collect Enough Samples

Drift detection requires sufficient data for statistical significance:

```python
# Minimum recommended samples
MIN_SAMPLES = 100  # For basic detection
RECOMMENDED = 500   # For reliable detection
IDEAL = 1000+       # For stable metrics
```

### 2. Set Appropriate Thresholds

Tune thresholds based on your domain:

```python
# Sensitive domains (healthcare, finance)
config = DriftConfig(
    warning_threshold=0.05,
    critical_threshold=0.1,
)

# Tolerant domains (recommendations)
config = DriftConfig(
    warning_threshold=0.15,
    critical_threshold=0.25,
)
```

### 3. Monitor the Right Features

Focus on features that matter:

```python
# High-impact features to monitor
important_features = [
    "transaction_amount",  # Core business metric
    "user_segment",        # Key input to model
]

# Less critical (can be noisier)
secondary_features = [
    "hour_of_day",         # Expected to vary
    "device_type",         # May shift naturally
]
```

### 4. Consider Seasonality

Some drift is expected. Account for it:

```python
# Compare to same period last year/month
client.set_reference_data(
    model_id=model.id,
    feature_statistics=last_year_same_period_stats,
)
```

## Next Steps

- [Models and Features](/docs/core-concepts/models-and-features) - Define your model structure
- [Reference Data](/docs/core-concepts/reference-data) - Set up baseline distributions
- [Alerting](/docs/core-concepts/alerting) - Configure drift alerts

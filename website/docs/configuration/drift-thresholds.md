---
sidebar_position: 2
title: Drift Thresholds
description: Configure drift detection thresholds and methods.
---

# Drift Thresholds

Tune drift detection sensitivity for your use case.

## Default Thresholds

| Level | Default | Interpretation |
|-------|---------|----------------|
| Warning | 0.1 | Moderate drift, worth monitoring |
| Critical | 0.2 | Significant drift, action needed |

## Configuring Thresholds

### Global Configuration

```bash
export SENTINEL_DRIFT_WARNING_THRESHOLD=0.1
export SENTINEL_DRIFT_CRITICAL_THRESHOLD=0.2
```

### Per-Model Configuration

```python
client.update_model(
    model_id=model.id,
    drift_warning_threshold=0.15,
    drift_critical_threshold=0.25,
)
```

### Python Configuration

```python
from sentinel.core.config import SentinelConfig, DriftConfig

config = SentinelConfig(
    drift=DriftConfig(
        default_warning_threshold=0.1,
        default_critical_threshold=0.2,
        default_method="auto",
        min_samples=100,
    )
)
```

## Threshold Guidelines

### By Industry

| Domain | Warning | Critical | Rationale |
|--------|---------|----------|-----------|
| Healthcare | 0.05 | 0.10 | Safety critical |
| Finance/Fraud | 0.05 | 0.10 | Regulatory compliance |
| Insurance | 0.10 | 0.20 | Industry standard (PSI) |
| E-commerce | 0.15 | 0.25 | More tolerant |
| Recommendations | 0.20 | 0.30 | Highest tolerance |

### By Model Criticality

```python
# Critical model (fraud, safety)
client.update_model(
    model_id=critical_model.id,
    drift_warning_threshold=0.05,
    drift_critical_threshold=0.10,
)

# Standard model
client.update_model(
    model_id=standard_model.id,
    drift_warning_threshold=0.10,
    drift_critical_threshold=0.20,
)

# Low-risk model (recommendations)
client.update_model(
    model_id=recommendation_model.id,
    drift_warning_threshold=0.20,
    drift_critical_threshold=0.30,
)
```

## Detection Methods

### Available Methods

| Method | Best For | Score Range |
|--------|----------|-------------|
| `auto` | Any | Varies |
| `ks_test` | Numeric | 0-1 |
| `psi` | Both | 0-∞ (typically 0-1) |
| `js_divergence` | Both | 0-1 |
| `chi_square` | Categorical | 0-∞ (normalized) |

### PSI Thresholds (Industry Standard)

For Population Stability Index:

| PSI Value | Interpretation |
|-----------|----------------|
| < 0.10 | No significant change |
| 0.10 - 0.25 | Moderate change |
| > 0.25 | Significant change |

```python
# PSI-specific thresholds
client.update_model(
    model_id=model.id,
    drift_method="psi",
    drift_warning_threshold=0.10,
    drift_critical_threshold=0.25,
)
```

### KS Test Thresholds

| Score | Interpretation |
|-------|----------------|
| < 0.10 | Similar distributions |
| 0.10 - 0.20 | Some difference |
| > 0.20 | Different distributions |

## Feature-Level Thresholds

Different thresholds per feature:

```python
client.update_model(
    model_id=model.id,
    feature_thresholds={
        "amount": {
            "warning": 0.05,
            "critical": 0.10,
        },
        "category": {
            "warning": 0.15,
            "critical": 0.25,
        },
    },
)
```

## Minimum Samples

Configure minimum samples required:

```bash
export SENTINEL_DRIFT_MIN_SAMPLES=100
```

| Sample Count | Reliability |
|--------------|-------------|
| 50 | Low - noisy results |
| 100 | Minimum recommended |
| 500 | Good reliability |
| 1000+ | High confidence |

## Automatic Adjustment

Consider seasonal or time-based adjustments:

```python
from datetime import datetime

# Example: Relax thresholds during known seasonal periods
current_month = datetime.now().month

if current_month in [11, 12]:  # Holiday season
    warning_threshold = 0.15
    critical_threshold = 0.25
else:
    warning_threshold = 0.10
    critical_threshold = 0.20

client.update_model(
    model_id=model.id,
    drift_warning_threshold=warning_threshold,
    drift_critical_threshold=critical_threshold,
)
```

## Monitoring Threshold Effectiveness

Track false positives/negatives:

```python
# Check if alerts correlate with actual model performance issues
alerts = client.list_alerts(model_id=model.id, severity="critical")

# Compare with model performance metrics
for alert in alerts:
    # Did accuracy actually drop after this alert?
    performance_change = check_model_performance(
        model_id=model.id,
        after_time=alert.created_at,
    )

    if performance_change < 0.01:
        print(f"Alert {alert.id} may be false positive")
```

## Best Practices

1. **Start conservative**: Begin with lower thresholds and adjust based on alert volume
2. **Monitor false positives**: Too many alerts = thresholds too low
3. **Track missed drift**: Validate thresholds catch real issues
4. **Review periodically**: Reassess thresholds quarterly
5. **Document rationale**: Record why specific thresholds were chosen

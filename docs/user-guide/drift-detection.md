# Drift Detection

Sentinel provides multiple drift detection algorithms, each suited for different data types and scenarios.

## Algorithms Overview

| Algorithm | Best For | Score Range | Key Metric |
|-----------|----------|-------------|------------|
| **KS Test** | Continuous numeric | 0-1 | Max CDF difference |
| **PSI** | All types | 0-∞ | Distribution divergence |
| **JS Divergence** | All types | 0-1 | Symmetric KL divergence |
| **Chi-Square** | Categorical | p-value | Frequency deviation |

## Kolmogorov-Smirnov Test

The KS test measures the maximum distance between two cumulative distribution functions (CDFs).

### When to Use

- Continuous numeric features
- When you need a distribution-free test
- When sample sizes are moderate (100-10,000)

### Interpretation

- **KS Statistic < 0.1**: Similar distributions
- **KS Statistic 0.1-0.2**: Moderate difference
- **KS Statistic > 0.2**: Significant difference

### Example

```python
from sentinel.drift import KSTestDetector

detector = KSTestDetector()
result = detector.detect(
    reference=training_values,
    current=production_values,
    feature_name="age",
)

print(f"KS Statistic: {result.statistic:.4f}")
print(f"P-value: {result.p_value:.4f}")
print(f"Drifted: {result.is_drifted}")
```

## Population Stability Index (PSI)

PSI is an industry-standard metric, especially in financial services, that measures how much a distribution has shifted.

### When to Use

- Monitoring feature distributions over time
- Credit scoring and risk models
- When you need interpretable thresholds

### Interpretation (Standard Thresholds)

| PSI Value | Interpretation |
|-----------|----------------|
| < 0.1 | No significant change |
| 0.1 - 0.2 | Slight change, monitor |
| > 0.2 | Significant change, action needed |

### How It Works

1. Bin the reference and current distributions
2. Calculate the proportion in each bin
3. Sum: PSI = Σ (Current% - Reference%) × ln(Current% / Reference%)

### Example

```python
from sentinel.drift import PSIDetector

detector = PSIDetector(n_bins=10)
result = detector.detect(
    reference=training_values,
    current=production_values,
    feature_name="income",
)

print(f"PSI Score: {result.statistic:.4f}")
```

## Jensen-Shannon Divergence

JS divergence is a symmetric, bounded measure derived from KL divergence.

### When to Use

- When you need a symmetric distance measure
- Comparing probability distributions
- When you want a bounded (0-1) score

### Properties

- **Symmetric**: D(P||Q) = D(Q||P)
- **Bounded**: Always between 0 and 1
- **Smooth**: No infinite values

### Example

```python
from sentinel.drift import JSDivergenceDetector

detector = JSDivergenceDetector(n_bins=20)
result = detector.detect(
    reference=ref_values,
    current=cur_values,
    feature_name="score",
)

print(f"JS Divergence: {result.statistic:.4f}")
```

## Chi-Square Test

The Chi-Square test compares observed frequencies against expected frequencies.

### When to Use

- Categorical features
- When categories are known and fixed
- When you have sufficient samples per category (>5)

### Example

```python
from sentinel.drift import ChiSquareDetector

detector = ChiSquareDetector()
result = detector.detect(
    reference=["A", "B", "A", "C", ...],
    current=["A", "A", "B", "C", ...],
    feature_name="category",
)

print(f"Chi-Square Statistic: {result.statistic:.4f}")
print(f"P-value: {result.p_value:.4f}")
```

## Unified Detector

Sentinel's `UnifiedDriftDetector` automatically selects the appropriate algorithm based on feature type:

```python
from sentinel.drift import UnifiedDriftDetector

detector = UnifiedDriftDetector()

# Automatically uses KS/PSI for numeric
numeric_result = detector.detect(
    reference=numeric_ref,
    current=numeric_cur,
    feature_name="amount",
)

# Automatically uses Chi-Square for categorical
categorical_result = detector.detect(
    reference=categorical_ref,
    current=categorical_cur,
    feature_name="category",
)
```

## Choosing the Right Algorithm

```mermaid
graph TD
    A[Feature Type?] -->|Numeric| B[Sample Size?]
    A -->|Categorical| C[Chi-Square]
    B -->|<100| D[KS Test]
    B -->|100-10000| E[PSI or KS Test]
    B -->|>10000| F[PSI]
```

### Recommendations

| Scenario | Recommended Algorithm |
|----------|----------------------|
| Real-time monitoring | PSI (fast, interpretable) |
| Statistical rigor | KS Test (with p-values) |
| Financial models | PSI (industry standard) |
| Categorical data | Chi-Square |
| Distribution comparison | JS Divergence |

## Configuration

```python
# In model registration
model = client.register_model(
    name="my-model",
    features=[...],
    # These affect drift scoring
    warning_threshold=0.1,
    critical_threshold=0.2,
)
```

## Next Steps

- [Monitoring Guide](monitoring.md) - Set up continuous monitoring
- [Alerting](alerting.md) - Configure drift alerts

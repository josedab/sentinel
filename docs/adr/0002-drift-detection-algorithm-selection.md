# ADR-0002: Drift Detection Algorithm Selection

## Status

Accepted

## Date

2024-01-15

## Context

Sentinel needs to detect when the distribution of incoming data differs significantly from the reference (training) distribution. This is crucial for ML model monitoring as data drift often leads to model performance degradation.

We need algorithms that can:
1. Handle both numeric and categorical features
2. Provide interpretable drift scores
3. Support configurable sensitivity thresholds
4. Scale to high-volume prediction streams

## Decision

We implement a multi-algorithm approach with automatic selection based on data type:

### Numeric Features

1. **Kolmogorov-Smirnov (KS) Test** - Primary detector
   - Non-parametric test comparing cumulative distribution functions
   - Returns both a statistic (D) and p-value
   - Works well for detecting any type of distribution shift

2. **Population Stability Index (PSI)** - Secondary detector
   - Binned comparison of distributions
   - Industry-standard metric in credit risk modeling
   - More interpretable thresholds (0.1 = warning, 0.2 = significant)

3. **Jensen-Shannon Divergence** - Alternative detector
   - Symmetric measure based on KL divergence
   - Bounded between 0 and 1
   - Handles zero-probability bins gracefully

### Categorical Features

1. **Chi-Square Test** - Primary detector
   - Tests independence between reference and current distributions
   - Returns statistic and p-value
   - Well-suited for comparing category frequencies

2. **PSI for Categorical** - Secondary detector
   - Adapted PSI using category bins
   - Consistent scoring across feature types

### Algorithm Selection Logic

The `UnifiedDriftDetector` automatically selects algorithms:

```python
def detect(self, feature: Feature, reference: array, current: array) -> DriftResult:
    if feature.data_type == DataType.NUMERIC:
        ks_result = self.ks_detector.detect(reference, current)
        psi_result = self.psi_detector.detect(reference, current)
        return self._combine_results(ks_result, psi_result)
    else:  # Categorical
        chi_result = self.chi_detector.detect(reference, current)
        return chi_result
```

## Consequences

### Positive

- **Robustness**: Multiple algorithms provide cross-validation
- **Flexibility**: Users can choose preferred algorithms per feature
- **Interpretability**: PSI thresholds are industry-standard
- **Completeness**: Full coverage of numeric and categorical types

### Negative

- **Complexity**: Multiple algorithms increase code and test surface
- **Performance**: Running multiple detectors adds computation time
- **Configuration**: Users may need guidance on algorithm selection

## Alternatives Considered

### Single Algorithm (KS Test Only)

**Rejected** because:
- KS test doesn't handle categorical data
- Some users prefer PSI's interpretability
- No cross-validation of results

### Machine Learning-Based Drift Detection

**Rejected** for initial implementation because:
- Adds significant complexity
- Requires model training overhead
- Traditional statistical tests are well-understood

*Note: May be added in future versions as an optional advanced detector.*

### Wasserstein Distance (Earth Mover's Distance)

**Considered for future implementation** because:
- Provides intuitive "distance" interpretation
- Handles multi-modal distributions well
- More computationally expensive than KS test

## References

- [Population Stability Index (PSI)](https://www.listendata.com/2015/05/population-stability-index.html)
- [Kolmogorov-Smirnov Test](https://en.wikipedia.org/wiki/Kolmogorov%E2%80%93Smirnov_test)
- [Jensen-Shannon Divergence](https://en.wikipedia.org/wiki/Jensen%E2%80%93Shannon_divergence)
- [Chi-Square Test](https://en.wikipedia.org/wiki/Chi-squared_test)

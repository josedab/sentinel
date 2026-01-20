# Drift Detectors Reference

Sentinel provides several drift detection algorithms, each suited for different data types and use cases.

## Base Interface

All detectors implement the `DriftDetector` interface:

```python
from sentinel.drift.base import DriftDetector

class DriftDetector(ABC):
    @abstractmethod
    def detect(
        self,
        reference: np.ndarray,
        current: np.ndarray,
        feature_name: str,
    ) -> DriftResult:
        """Detect drift between reference and current distributions."""
        pass
```

## KSTestDetector

Kolmogorov-Smirnov test for continuous distributions.

```python
from sentinel.drift import KSTestDetector

detector = KSTestDetector(
    warning_threshold=0.1,
    critical_threshold=0.2,
)

result = detector.detect(
    reference=np.array([1.0, 2.0, 3.0, ...]),
    current=np.array([1.5, 2.5, 3.5, ...]),
    feature_name="amount",
)

print(f"KS Statistic: {result.statistic}")
print(f"P-value: {result.p_value}")
print(f"Status: {result.status}")
```

**Parameters:**
- `warning_threshold` (float): Score for warning status
- `critical_threshold` (float): Score for critical status

**Best for:**
- Continuous numeric features
- Distribution-free testing
- Medium sample sizes (100-10,000)

## PSIDetector

Population Stability Index for distribution comparison.

```python
from sentinel.drift import PSIDetector

detector = PSIDetector(
    n_bins=10,
    warning_threshold=0.1,
    critical_threshold=0.2,
)

result = detector.detect(
    reference=reference_values,
    current=current_values,
    feature_name="income",
)

print(f"PSI Score: {result.statistic}")
```

**Parameters:**
- `n_bins` (int): Number of bins for discretization
- `warning_threshold`, `critical_threshold` (float): Thresholds

**Best for:**
- Any feature type (numeric or categorical)
- Industry-standard interpretability
- Financial/credit scoring models

### PSI Interpretation

| PSI Value | Interpretation |
|-----------|----------------|
| < 0.1 | No significant change |
| 0.1 - 0.2 | Moderate change |
| > 0.2 | Significant change |

## JSDivergenceDetector

Jensen-Shannon divergence for distribution comparison.

```python
from sentinel.drift import JSDivergenceDetector

detector = JSDivergenceDetector(
    n_bins=20,
    warning_threshold=0.1,
    critical_threshold=0.2,
)

result = detector.detect(
    reference=ref_values,
    current=cur_values,
    feature_name="score",
)

print(f"JS Divergence: {result.statistic}")  # Always 0-1
```

**Parameters:**
- `n_bins` (int): Bins for discretization
- `warning_threshold`, `critical_threshold` (float): Thresholds

**Properties:**
- Symmetric: D(P||Q) = D(Q||P)
- Bounded: 0 ≤ JS ≤ 1
- Smooth: No infinite values

**Best for:**
- Probability distribution comparison
- When symmetric distance is needed
- Mixed feature types

## ChiSquareDetector

Chi-square test for categorical features.

```python
from sentinel.drift import ChiSquareDetector

detector = ChiSquareDetector(
    warning_threshold=0.1,
    critical_threshold=0.2,
)

result = detector.detect(
    reference=np.array(["A", "B", "A", "C", ...]),
    current=np.array(["A", "A", "B", "C", ...]),
    feature_name="category",
)

print(f"Chi-Square Statistic: {result.statistic}")
print(f"P-value: {result.p_value}")
```

**Parameters:**
- `warning_threshold`, `critical_threshold` (float): Thresholds

**Requirements:**
- Categorical data
- Sufficient samples per category (≥5 recommended)

**Best for:**
- Categorical features
- Testing frequency distributions
- When p-values are needed

## UnifiedDriftDetector

Automatically selects the appropriate detector based on data type.

```python
from sentinel.drift import UnifiedDriftDetector
from sentinel.core.types import DataType

detector = UnifiedDriftDetector(
    numeric_detector="psi",  # or "ks_test", "js_divergence"
    categorical_detector="chi_square",  # or "psi"
    warning_threshold=0.1,
    critical_threshold=0.2,
)

# Automatically uses appropriate detector
numeric_result = detector.detect(
    reference=numeric_ref,
    current=numeric_cur,
    feature_name="amount",
    data_type=DataType.NUMERIC,
)

categorical_result = detector.detect(
    reference=categorical_ref,
    current=categorical_cur,
    feature_name="category",
    data_type=DataType.CATEGORICAL,
)
```

**Parameters:**
- `numeric_detector` (str): Algorithm for numeric features
- `categorical_detector` (str): Algorithm for categorical features
- `warning_threshold`, `critical_threshold` (float): Default thresholds

## DriftResult

All detectors return a `DriftResult` object:

```python
@dataclass
class DriftResult:
    feature_name: str       # Name of analyzed feature
    detector_type: str      # Algorithm used (e.g., "psi")
    statistic: float        # Test statistic value
    p_value: float | None   # P-value if applicable
    drift_score: float      # Normalized score (0-1)
    status: DriftStatus     # NO_DRIFT, WARNING, or CRITICAL
    threshold_warning: float
    threshold_critical: float
    metadata: dict          # Additional info
```

## Creating Custom Detectors

Extend `DriftDetector` to create custom algorithms:

```python
from sentinel.drift.base import DriftDetector
from sentinel.core.models import DriftResult
from sentinel.core.types import DriftStatus

class WassersteinDetector(DriftDetector):
    """Wasserstein distance detector."""

    name = "wasserstein"

    def __init__(
        self,
        warning_threshold: float = 0.1,
        critical_threshold: float = 0.2,
    ):
        self.warning_threshold = warning_threshold
        self.critical_threshold = critical_threshold

    def detect(
        self,
        reference: np.ndarray,
        current: np.ndarray,
        feature_name: str,
    ) -> DriftResult:
        from scipy.stats import wasserstein_distance

        distance = wasserstein_distance(reference, current)

        # Normalize to 0-1 scale
        max_distance = np.std(reference) * 3
        score = min(distance / max_distance, 1.0)

        status = DriftStatus.from_score(
            score,
            self.warning_threshold,
            self.critical_threshold,
        )

        return DriftResult(
            feature_name=feature_name,
            detector_type=self.name,
            statistic=distance,
            p_value=None,
            drift_score=score,
            status=status,
            threshold_warning=self.warning_threshold,
            threshold_critical=self.critical_threshold,
        )
```

## Algorithm Selection Guide

| Scenario | Recommended |
|----------|-------------|
| Continuous numeric | KS Test or PSI |
| Categorical | Chi-Square |
| Mixed types | Unified Detector |
| Financial models | PSI |
| Need p-values | KS Test or Chi-Square |
| Bounded score | JS Divergence |
| High volume | PSI (fastest) |

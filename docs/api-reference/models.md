# Core Models Reference

Sentinel uses Pydantic models for data validation and serialization.

## Feature

Definition of a model feature.

```python
from sentinel.core.models import Feature
from sentinel.core.types import DataType

feature = Feature(
    name="age",
    data_type=DataType.NUMERIC,
    description="User age in years",
    importance=0.8,
)
```

**Fields:**
- `name` (str): Feature name
- `data_type` (DataType): NUMERIC, CATEGORICAL, BOOLEAN, TEXT, or UNKNOWN
- `description` (str, optional): Human-readable description
- `importance` (float, optional): Feature importance score (0.0-1.0)

## ModelConfig

Configuration for a monitored model.

```python
from sentinel.core.models import ModelConfig

config = ModelConfig(
    name="fraud-detector",
    version="2.1.0",
    description="Real-time fraud detection model",
    features=[...],
    prediction_type="classification",
    drift_check_interval_minutes=60,
    min_samples_for_drift=100,
    warning_threshold=0.1,
    critical_threshold=0.2,
    alert_on_warning=True,
    alert_on_critical=True,
    alert_channels=["slack", "email"],
)
```

**Fields:**
- `id` (str): Auto-generated UUID
- `name` (str): Model name
- `version` (str): Model version
- `description` (str, optional): Description
- `features` (list[Feature]): Feature definitions
- `prediction_type` (str): "classification" or "regression"
- `created_at`, `updated_at` (datetime): Timestamps
- `drift_check_interval_minutes` (int): Check interval (default: 60)
- `min_samples_for_drift` (int): Minimum samples (default: 100)
- `warning_threshold` (float): Warning threshold (default: 0.1)
- `critical_threshold` (float): Critical threshold (default: 0.2)
- `alert_on_warning`, `alert_on_critical` (bool): Alert settings
- `alert_channels` (list[str]): Channel names for alerts

## Prediction

A single prediction record.

```python
from sentinel.core.models import Prediction

prediction = Prediction(
    model_id="model-uuid",
    features={"age": 28, "income": 50000},
    prediction=1,
    prediction_proba=[0.3, 0.7],
    actual=1,  # Optional ground truth
    metadata={"request_id": "abc123"},
)
```

**Fields:**
- `id` (str): Auto-generated UUID
- `model_id` (str): Associated model ID
- `timestamp` (datetime): Prediction time
- `features` (dict): Input feature values
- `prediction` (Any): Model output
- `prediction_proba` (list[float], optional): Class probabilities
- `actual` (Any, optional): Ground truth value
- `metadata` (dict): Additional metadata

## DriftResult

Result from drift detection on a single feature.

```python
from sentinel.core.models import DriftResult
from sentinel.core.types import DriftStatus

result = DriftResult(
    feature_name="age",
    detector_type="psi",
    statistic=0.15,
    p_value=0.03,
    drift_score=0.15,
    status=DriftStatus.WARNING,
    threshold_warning=0.1,
    threshold_critical=0.2,
)
```

**Fields:**
- `feature_name` (str): Feature analyzed
- `detector_type` (str): Algorithm used
- `statistic` (float): Test statistic
- `p_value` (float, optional): P-value if applicable
- `drift_score` (float): Normalized score (0-1)
- `status` (DriftStatus): NO_DRIFT, WARNING, or CRITICAL
- `threshold_warning`, `threshold_critical` (float): Thresholds used

## DriftReport

Comprehensive drift analysis report.

```python
from sentinel.core.models import DriftReport

report = DriftReport(
    model_id="model-uuid",
    reference_start=datetime(2024, 1, 1),
    reference_end=datetime(2024, 1, 7),
    current_start=datetime(2024, 1, 8),
    current_end=datetime(2024, 1, 15),
    n_reference=10000,
    n_current=1000,
    feature_results=[...],
    overall_status=DriftStatus.WARNING,
    overall_score=0.15,
)

# Properties
drifted = report.drifted_features  # List of drifted feature names
critical = report.critical_features  # List of critical features
```

**Fields:**
- `id` (str): Report UUID
- `model_id` (str): Model identifier
- `timestamp` (datetime): Report generation time
- `reference_start`, `reference_end` (datetime): Reference period
- `current_start`, `current_end` (datetime): Analysis period
- `n_reference`, `n_current` (int): Sample counts
- `feature_results` (list[DriftResult]): Per-feature results
- `prediction_result` (DriftResult, optional): Prediction drift
- `overall_status` (DriftStatus): Aggregate status
- `overall_score` (float): Aggregate score

## Alert

Alert notification record.

```python
from sentinel.core.models import Alert
from sentinel.core.types import AlertSeverity

alert = Alert(
    model_id="model-uuid",
    severity=AlertSeverity.WARNING,
    title="Drift Detected: my-model",
    message="Significant drift detected in feature 'age'",
    drift_report_id="report-uuid",
)

# Acknowledge
alert.acknowledge(by="operator@example.com")
```

**Fields:**
- `id` (str): Alert UUID
- `model_id` (str): Associated model
- `timestamp` (datetime): Alert creation time
- `severity` (AlertSeverity): INFO, WARNING, or CRITICAL
- `title` (str): Alert title
- `message` (str): Detailed message
- `drift_report_id` (str, optional): Associated report
- `acknowledged` (bool): Acknowledgment status
- `acknowledged_at`, `acknowledged_by` (optional): Acknowledgment details

## ReferenceDataset

Baseline data for drift comparison.

```python
from sentinel.core.models import ReferenceDataset

ref = ReferenceDataset(
    model_id="model-uuid",
    n_samples=10000,
    feature_statistics={
        "age": {"mean": 35, "std": 12, "min": 18, "max": 80},
        "category": {"categories": ["A", "B"], "counts": [6000, 4000]},
    },
    prediction_statistics={
        "classes": [0, 1],
        "counts": [8000, 2000],
    },
)
```

## Enums

### DataType

```python
from sentinel.core.types import DataType

DataType.NUMERIC      # Continuous numeric values
DataType.CATEGORICAL  # Discrete categories
DataType.BOOLEAN      # True/False values
DataType.TEXT         # Free-form text
DataType.UNKNOWN      # Unknown/unspecified
```

### DriftStatus

```python
from sentinel.core.types import DriftStatus

DriftStatus.NO_DRIFT  # score < warning_threshold
DriftStatus.WARNING   # warning_threshold <= score < critical_threshold
DriftStatus.CRITICAL  # score >= critical_threshold
DriftStatus.UNKNOWN   # Could not determine

# Properties
status.is_drifted  # True if WARNING or CRITICAL
```

### AlertSeverity

```python
from sentinel.core.types import AlertSeverity

AlertSeverity.INFO      # Informational
AlertSeverity.WARNING   # Requires attention
AlertSeverity.CRITICAL  # Immediate action needed

# Properties
severity.priority  # 0 (INFO) to 2 (CRITICAL)
```

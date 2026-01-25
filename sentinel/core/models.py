"""Core Pydantic models for Sentinel."""

from datetime import datetime
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from sentinel.core.types import AlertSeverity, DataType, DriftStatus

__all__ = [
    "generate_uuid",
    "utc_now",
    "Feature",
    "Prediction",
    "DriftResult",
    "DriftReport",
    "Alert",
    "ModelConfig",
    "ReferenceDataset",
    "HealthStatus",
    "PaginatedResponse",
]


def generate_uuid() -> str:
    """Generate a UUID string."""
    return str(uuid4())


def utc_now() -> datetime:
    """Get current UTC datetime."""
    return datetime.utcnow()


class Feature(BaseModel):
    """Definition of a model feature."""

    model_config = ConfigDict(frozen=True)

    name: str = Field(..., description="Feature name")
    data_type: DataType = Field(default=DataType.UNKNOWN, description="Data type")
    description: str | None = Field(default=None, description="Feature description")
    importance: float | None = Field(
        default=None, ge=0.0, le=1.0, description="Feature importance score"
    )


class Prediction(BaseModel):
    """A single prediction record."""

    model_config = ConfigDict(frozen=True, protected_namespaces=())

    id: str = Field(default_factory=generate_uuid, description="Unique prediction ID")
    model_id: str = Field(..., description="Model identifier")
    timestamp: datetime = Field(default_factory=utc_now, description="Prediction timestamp")
    features: dict[str, Any] = Field(..., description="Input feature values")
    prediction: Any = Field(..., description="Model prediction output")
    prediction_proba: list[float] | None = Field(
        default=None, description="Prediction probabilities for classification"
    )
    actual: Any | None = Field(default=None, description="Actual ground truth value")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class DriftResult(BaseModel):
    """Result from a drift detection test on a single feature."""

    model_config = ConfigDict(frozen=True)

    feature_name: str = Field(..., description="Name of the feature analyzed")
    detector_type: str = Field(..., description="Type of drift detector used")
    statistic: float = Field(..., description="Test statistic value")
    p_value: float | None = Field(default=None, description="P-value if applicable")
    drift_score: float = Field(..., ge=0.0, description="Normalized drift score (0-1)")
    status: DriftStatus = Field(..., description="Drift status determination")
    threshold_warning: float = Field(default=0.1, description="Warning threshold")
    threshold_critical: float = Field(default=0.2, description="Critical threshold")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class DriftReport(BaseModel):
    """Comprehensive drift report for a model."""

    model_config = ConfigDict(frozen=True, protected_namespaces=())

    id: str = Field(default_factory=generate_uuid, description="Report ID")
    model_id: str = Field(..., description="Model identifier")
    timestamp: datetime = Field(default_factory=utc_now, description="Report timestamp")
    reference_start: datetime = Field(..., description="Reference period start")
    reference_end: datetime = Field(..., description="Reference period end")
    current_start: datetime = Field(..., description="Current period start")
    current_end: datetime = Field(..., description="Current period end")
    n_reference: int = Field(..., ge=0, description="Number of reference samples")
    n_current: int = Field(..., ge=0, description="Number of current samples")
    feature_results: list[DriftResult] = Field(
        default_factory=list, description="Per-feature drift results"
    )
    prediction_result: DriftResult | None = Field(
        default=None, description="Prediction distribution drift result"
    )
    overall_status: DriftStatus = Field(..., description="Overall drift status")
    overall_score: float = Field(..., ge=0.0, description="Aggregate drift score")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")

    @property
    def drifted_features(self) -> list[str]:
        """Get list of features that have drifted."""
        return [r.feature_name for r in self.feature_results if r.status.is_drifted]

    @property
    def critical_features(self) -> list[str]:
        """Get list of features with critical drift."""
        return [
            r.feature_name
            for r in self.feature_results
            if r.status == DriftStatus.CRITICAL
        ]


class Alert(BaseModel):
    """Alert notification record."""

    model_config = ConfigDict(frozen=False, protected_namespaces=())

    id: str = Field(default_factory=generate_uuid, description="Alert ID")
    model_id: str = Field(..., description="Model identifier")
    timestamp: datetime = Field(default_factory=utc_now, description="Alert timestamp")
    severity: AlertSeverity = Field(..., description="Alert severity")
    title: str = Field(..., description="Alert title")
    message: str = Field(..., description="Alert message")
    drift_report_id: str | None = Field(
        default=None, description="Associated drift report ID"
    )
    acknowledged: bool = Field(default=False, description="Whether alert was acknowledged")
    acknowledged_at: datetime | None = Field(
        default=None, description="Acknowledgment timestamp"
    )
    acknowledged_by: str | None = Field(default=None, description="Who acknowledged")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")

    def acknowledge(self, by: str | None = None) -> None:
        """Mark alert as acknowledged."""
        self.acknowledged = True
        self.acknowledged_at = utc_now()
        self.acknowledged_by = by


class ModelConfig(BaseModel):
    """Configuration for a monitored model."""

    model_config = ConfigDict(frozen=False)

    id: str = Field(default_factory=generate_uuid, description="Model ID")
    name: str = Field(..., description="Model name")
    version: str = Field(default="1.0.0", description="Model version")
    description: str | None = Field(default=None, description="Model description")
    features: list[Feature] = Field(default_factory=list, description="Feature definitions")
    prediction_type: str = Field(
        default="classification", description="Type: classification or regression"
    )
    created_at: datetime = Field(default_factory=utc_now, description="Creation timestamp")
    updated_at: datetime = Field(default_factory=utc_now, description="Last update timestamp")

    # Monitoring settings
    drift_check_interval_minutes: int = Field(
        default=60, ge=1, description="Drift check interval"
    )
    min_samples_for_drift: int = Field(
        default=100, ge=10, description="Minimum samples for drift detection"
    )
    warning_threshold: float = Field(
        default=0.1, ge=0.0, le=1.0, description="Warning drift threshold"
    )
    critical_threshold: float = Field(
        default=0.2, ge=0.0, le=1.0, description="Critical drift threshold"
    )

    # Alert settings
    alert_on_warning: bool = Field(default=True, description="Alert on warning drift")
    alert_on_critical: bool = Field(default=True, description="Alert on critical drift")
    alert_channels: list[str] = Field(
        default_factory=list, description="Alert channel names"
    )

    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class ReferenceDataset(BaseModel):
    """Reference dataset for drift comparison."""

    model_config = ConfigDict(frozen=True, protected_namespaces=())

    id: str = Field(default_factory=generate_uuid, description="Dataset ID")
    model_id: str = Field(..., description="Model identifier")
    created_at: datetime = Field(default_factory=utc_now, description="Creation timestamp")
    n_samples: int = Field(..., ge=1, description="Number of samples")
    feature_statistics: dict[str, dict[str, Any]] = Field(
        ..., description="Per-feature statistics"
    )
    prediction_statistics: dict[str, Any] | None = Field(
        default=None, description="Prediction distribution statistics"
    )
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class HealthStatus(BaseModel):
    """API health status response."""

    status: str = Field(default="healthy", description="Health status")
    version: str = Field(..., description="API version")
    timestamp: datetime = Field(default_factory=utc_now, description="Check timestamp")
    components: dict[str, str] = Field(
        default_factory=dict, description="Component statuses"
    )


class PaginatedResponse(BaseModel):
    """Paginated API response wrapper."""

    items: list[Any] = Field(..., description="Response items")
    total: int = Field(..., ge=0, description="Total item count")
    page: int = Field(default=1, ge=1, description="Current page")
    page_size: int = Field(default=50, ge=1, le=1000, description="Items per page")
    has_more: bool = Field(..., description="Whether more items exist")

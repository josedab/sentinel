"""Type definitions and enums for Sentinel."""

from enum import Enum
from typing import Any, Dict, List, Union

import numpy as np
import numpy.typing as npt

__all__ = [
    "FeatureValue",
    "FeatureArray",
    "FeatureDict",
    "NumericArray",
    "DataType",
    "DriftStatus",
    "AlertSeverity",
    "DetectorType",
    "MonitoringMode",
    "StorageBackend",
]

# Type aliases for feature values and arrays
FeatureValue = Union[float, int, str, bool, None]
FeatureArray = Union[List[FeatureValue], npt.NDArray[Any]]
FeatureDict = Dict[str, FeatureValue]
NumericArray = npt.NDArray[np.floating[Any]]


class DataType(str, Enum):
    """Data type classification for features."""

    NUMERIC = "numeric"
    CATEGORICAL = "categorical"
    BOOLEAN = "boolean"
    TEXT = "text"
    UNKNOWN = "unknown"

    @classmethod
    def infer(cls, values: FeatureArray) -> "DataType":
        """Infer data type from a sample of values.

        Args:
            values: Array of feature values to analyze.

        Returns:
            Inferred DataType for the values.
        """
        if isinstance(values, np.ndarray):
            if np.issubdtype(values.dtype, np.floating):
                return cls.NUMERIC
            if np.issubdtype(values.dtype, np.integer):
                return cls.NUMERIC
            if np.issubdtype(values.dtype, np.bool_):
                return cls.BOOLEAN

        # Convert to list for analysis
        sample = list(values) if not isinstance(values, list) else values
        sample = [v for v in sample if v is not None]

        if not sample:
            return cls.UNKNOWN

        # Check types
        types = {type(v) for v in sample}

        if types <= {int, float, np.float64, np.int64}:
            return cls.NUMERIC
        if types <= {bool, np.bool_}:
            return cls.BOOLEAN
        if types <= {str}:
            # Check if it looks like categorical (limited unique values)
            unique_ratio = len(set(sample)) / len(sample)
            if unique_ratio < 0.5 or len(set(sample)) < 20:
                return cls.CATEGORICAL
            return cls.TEXT

        return cls.UNKNOWN


class DriftStatus(str, Enum):
    """Status indicating the level of detected drift."""

    NO_DRIFT = "no_drift"
    WARNING = "warning"
    CRITICAL = "critical"
    UNKNOWN = "unknown"

    @classmethod
    def from_score(
        cls,
        score: float,
        warning_threshold: float = 0.1,
        critical_threshold: float = 0.2,
    ) -> "DriftStatus":
        """Determine drift status from a drift score.

        Args:
            score: Drift score (typically 0-1, higher means more drift).
            warning_threshold: Score threshold for warning status.
            critical_threshold: Score threshold for critical status.

        Returns:
            Appropriate DriftStatus based on thresholds.
        """
        if score >= critical_threshold:
            return cls.CRITICAL
        if score >= warning_threshold:
            return cls.WARNING
        return cls.NO_DRIFT

    @property
    def is_drifted(self) -> bool:
        """Check if this status indicates drift."""
        return self in (DriftStatus.WARNING, DriftStatus.CRITICAL)


class AlertSeverity(str, Enum):
    """Severity level for alerts."""

    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"

    @classmethod
    def from_drift_status(cls, status: DriftStatus) -> "AlertSeverity":
        """Convert drift status to alert severity.

        Args:
            status: The drift status to convert.

        Returns:
            Corresponding alert severity.
        """
        mapping = {
            DriftStatus.NO_DRIFT: cls.INFO,
            DriftStatus.WARNING: cls.WARNING,
            DriftStatus.CRITICAL: cls.CRITICAL,
            DriftStatus.UNKNOWN: cls.INFO,
        }
        return mapping[status]

    @property
    def priority(self) -> int:
        """Numeric priority (higher = more severe)."""
        priorities = {
            AlertSeverity.INFO: 0,
            AlertSeverity.WARNING: 1,
            AlertSeverity.CRITICAL: 2,
        }
        return priorities[self]


class DetectorType(str, Enum):
    """Types of drift detection algorithms."""

    KS_TEST = "ks_test"
    PSI = "psi"
    JS_DIVERGENCE = "js_divergence"
    CHI_SQUARE = "chi_square"


class MonitoringMode(str, Enum):
    """Mode of monitoring operation."""

    BATCH = "batch"
    STREAMING = "streaming"


class StorageBackend(str, Enum):
    """Supported storage backends."""

    SQLITE = "sqlite"
    MEMORY = "memory"

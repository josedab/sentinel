"""Abstract base class for drift detectors."""

from abc import ABC, abstractmethod
from typing import Any

import numpy as np
import numpy.typing as npt

from sentinel.core.models import DriftResult
from sentinel.core.types import DataType, DriftStatus


class DriftDetector(ABC):
    """Abstract base class for drift detection algorithms."""

    name: str = "base"
    supported_types: list[DataType] = []

    def __init__(
        self,
        warning_threshold: float = 0.1,
        critical_threshold: float = 0.2,
    ) -> None:
        """Initialize detector with thresholds.

        Args:
            warning_threshold: Threshold for warning drift status.
            critical_threshold: Threshold for critical drift status.
        """
        self.warning_threshold = warning_threshold
        self.critical_threshold = critical_threshold

    @abstractmethod
    def detect(
        self,
        reference: npt.NDArray[Any],
        current: npt.NDArray[Any],
        feature_name: str = "feature",
    ) -> DriftResult:
        """Detect drift between reference and current distributions.

        Args:
            reference: Reference distribution samples.
            current: Current distribution samples.
            feature_name: Name of the feature being analyzed.

        Returns:
            DriftResult containing detection results.
        """
        pass

    def supports_type(self, data_type: DataType) -> bool:
        """Check if detector supports the given data type.

        Args:
            data_type: Data type to check.

        Returns:
            True if supported, False otherwise.
        """
        return data_type in self.supported_types

    def _determine_status(self, drift_score: float) -> DriftStatus:
        """Determine drift status from score.

        Args:
            drift_score: Computed drift score.

        Returns:
            DriftStatus based on thresholds.
        """
        return DriftStatus.from_score(
            drift_score,
            self.warning_threshold,
            self.critical_threshold,
        )

    def _clean_array(
        self, arr: npt.NDArray[Any], numeric: bool = True
    ) -> npt.NDArray[Any]:
        """Clean array by removing invalid values.

        Args:
            arr: Input array.
            numeric: If True, remove NaN/Inf values.

        Returns:
            Cleaned array.
        """
        if numeric:
            arr = np.asarray(arr, dtype=float)
            return arr[np.isfinite(arr)]
        return np.asarray(arr)

    def _validate_inputs(
        self,
        reference: npt.NDArray[Any],
        current: npt.NDArray[Any],
        min_samples: int = 10,
    ) -> tuple[npt.NDArray[Any], npt.NDArray[Any]]:
        """Validate and clean input arrays.

        Args:
            reference: Reference distribution samples.
            current: Current distribution samples.
            min_samples: Minimum required samples.

        Returns:
            Tuple of (cleaned_reference, cleaned_current).

        Raises:
            ValueError: If arrays have insufficient samples.
        """
        ref_clean = self._clean_array(reference)
        cur_clean = self._clean_array(current)

        if len(ref_clean) < min_samples:
            raise ValueError(
                f"Reference has insufficient samples: {len(ref_clean)} < {min_samples}"
            )
        if len(cur_clean) < min_samples:
            raise ValueError(
                f"Current has insufficient samples: {len(cur_clean)} < {min_samples}"
            )

        return ref_clean, cur_clean

    def _create_result(
        self,
        feature_name: str,
        statistic: float,
        drift_score: float,
        p_value: float | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> DriftResult:
        """Create a DriftResult with the detector's settings.

        Args:
            feature_name: Name of the analyzed feature.
            statistic: Test statistic value.
            drift_score: Normalized drift score.
            p_value: P-value if applicable.
            metadata: Additional metadata.

        Returns:
            Configured DriftResult.
        """
        return DriftResult(
            feature_name=feature_name,
            detector_type=self.name,
            statistic=statistic,
            p_value=p_value,
            drift_score=drift_score,
            status=self._determine_status(drift_score),
            threshold_warning=self.warning_threshold,
            threshold_critical=self.critical_threshold,
            metadata=metadata or {},
        )

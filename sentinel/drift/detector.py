"""Unified drift detector that orchestrates multiple detection algorithms."""

from typing import Any

import numpy as np
import numpy.typing as npt

from sentinel.core.models import DriftResult
from sentinel.core.types import DataType, DetectorType, DriftStatus
from sentinel.drift.base import DriftDetector
from sentinel.drift.chi_square import ChiSquareDetector
from sentinel.drift.js_divergence import JSDivergenceDetector
from sentinel.drift.ks_test import KSTestDetector
from sentinel.drift.psi import PSIDetector


class UnifiedDriftDetector:
    """Unified detector that selects and runs appropriate drift algorithms.

    This class automatically selects the best drift detection algorithm
    based on data type and aggregates results across multiple features.
    """

    def __init__(
        self,
        warning_threshold: float = 0.1,
        critical_threshold: float = 0.2,
        default_detector: DetectorType = DetectorType.PSI,
    ) -> None:
        """Initialize unified detector.

        Args:
            warning_threshold: Threshold for warning drift status.
            critical_threshold: Threshold for critical drift status.
            default_detector: Default detector for numeric data.
        """
        self.warning_threshold = warning_threshold
        self.critical_threshold = critical_threshold
        self.default_detector = default_detector

        # Initialize all detectors
        self._detectors: dict[DetectorType, DriftDetector] = {
            DetectorType.KS_TEST: KSTestDetector(warning_threshold, critical_threshold),
            DetectorType.PSI: PSIDetector(warning_threshold, critical_threshold),
            DetectorType.JS_DIVERGENCE: JSDivergenceDetector(
                warning_threshold, critical_threshold
            ),
            DetectorType.CHI_SQUARE: ChiSquareDetector(
                warning_threshold, critical_threshold
            ),
        }

    def get_detector(self, detector_type: DetectorType) -> DriftDetector:
        """Get a specific detector by type.

        Args:
            detector_type: Type of detector to retrieve.

        Returns:
            The requested detector instance.
        """
        return self._detectors[detector_type]

    def select_detector(self, data_type: DataType) -> DriftDetector:
        """Select appropriate detector for a data type.

        Args:
            data_type: Type of data to analyze.

        Returns:
            Most appropriate detector for the data type.
        """
        if data_type in (DataType.CATEGORICAL, DataType.BOOLEAN):
            return self._detectors[DetectorType.CHI_SQUARE]
        if data_type == DataType.NUMERIC:
            return self._detectors[self.default_detector]
        # Default to PSI for unknown types
        return self._detectors[DetectorType.PSI]

    def detect(
        self,
        reference: npt.NDArray[Any],
        current: npt.NDArray[Any],
        feature_name: str = "feature",
        data_type: DataType | None = None,
        detector_type: DetectorType | None = None,
    ) -> DriftResult:
        """Detect drift for a single feature.

        Args:
            reference: Reference distribution samples.
            current: Current distribution samples.
            feature_name: Name of the feature.
            data_type: Optional data type (inferred if not provided).
            detector_type: Optional specific detector to use.

        Returns:
            DriftResult for the feature.
        """
        # Infer data type if not provided
        if data_type is None:
            data_type = DataType.infer(reference)

        # Select detector
        if detector_type is not None:
            detector = self._detectors[detector_type]
        else:
            detector = self.select_detector(data_type)

        return detector.detect(reference, current, feature_name)

    def detect_multi(
        self,
        reference_data: dict[str, npt.NDArray[Any]],
        current_data: dict[str, npt.NDArray[Any]],
        data_types: dict[str, DataType] | None = None,
    ) -> list[DriftResult]:
        """Detect drift for multiple features.

        Args:
            reference_data: Dict mapping feature names to reference arrays.
            current_data: Dict mapping feature names to current arrays.
            data_types: Optional dict mapping feature names to data types.

        Returns:
            List of DriftResults for each feature.
        """
        data_types = data_types or {}
        results = []

        for feature_name in reference_data:
            if feature_name not in current_data:
                continue

            ref = reference_data[feature_name]
            cur = current_data[feature_name]

            data_type = data_types.get(feature_name)
            result = self.detect(ref, cur, feature_name, data_type)
            results.append(result)

        return results

    def compute_aggregate_score(
        self,
        results: list[DriftResult],
        method: str = "max",
        feature_weights: dict[str, float] | None = None,
    ) -> float:
        """Compute aggregate drift score from multiple feature results.

        Args:
            results: List of DriftResults.
            method: Aggregation method ('max', 'mean', 'weighted_mean').
            feature_weights: Optional weights for weighted_mean method.

        Returns:
            Aggregate drift score.
        """
        if not results:
            return 0.0

        scores = [r.drift_score for r in results]

        if method == "max":
            return max(scores)
        elif method == "mean":
            return float(np.mean(scores))
        elif method == "weighted_mean" and feature_weights:
            weights = []
            weighted_scores = []
            for r in results:
                w = feature_weights.get(r.feature_name, 1.0)
                weights.append(w)
                weighted_scores.append(r.drift_score * w)
            return sum(weighted_scores) / sum(weights) if weights else 0.0
        else:
            return float(np.mean(scores))

    def compute_aggregate_status(
        self,
        results: list[DriftResult],
    ) -> DriftStatus:
        """Compute aggregate drift status from multiple results.

        Args:
            results: List of DriftResults.

        Returns:
            Most severe drift status found.
        """
        if not results:
            return DriftStatus.UNKNOWN

        statuses = [r.status for r in results]

        if DriftStatus.CRITICAL in statuses:
            return DriftStatus.CRITICAL
        if DriftStatus.WARNING in statuses:
            return DriftStatus.WARNING
        return DriftStatus.NO_DRIFT

    def run_all_detectors(
        self,
        reference: npt.NDArray[Any],
        current: npt.NDArray[Any],
        feature_name: str = "feature",
    ) -> dict[DetectorType, DriftResult]:
        """Run all applicable detectors on the data.

        Useful for comparing detector outputs.

        Args:
            reference: Reference distribution samples.
            current: Current distribution samples.
            feature_name: Name of the feature.

        Returns:
            Dict mapping detector types to their results.
        """
        data_type = DataType.infer(reference)
        results = {}

        for det_type, detector in self._detectors.items():
            if detector.supports_type(data_type):
                try:
                    results[det_type] = detector.detect(
                        reference, current, feature_name
                    )
                except Exception:
                    # Skip detectors that fail
                    pass

        return results

"""Feature-level drift monitoring."""

from datetime import datetime
from typing import Any

import numpy as np
import numpy.typing as npt

from sentinel.core.models import DriftResult, Feature, ReferenceDataset
from sentinel.core.types import DataType, DriftStatus
from sentinel.drift.detector import UnifiedDriftDetector
from sentinel.drift.utils import compute_statistics
from sentinel.exceptions import InsufficientDataError, ReferenceDataNotFoundError


class FeatureMonitor:
    """Monitor for tracking drift in individual features.

    Manages reference distributions and computes drift for each
    feature independently.
    """

    def __init__(
        self,
        model_id: str,
        features: list[Feature],
        warning_threshold: float = 0.1,
        critical_threshold: float = 0.2,
        min_samples: int = 100,
    ) -> None:
        """Initialize feature monitor.

        Args:
            model_id: ID of the model being monitored.
            features: List of feature definitions.
            warning_threshold: Threshold for warning status.
            critical_threshold: Threshold for critical status.
            min_samples: Minimum samples required for drift detection.
        """
        self.model_id = model_id
        self.features = {f.name: f for f in features}
        self.warning_threshold = warning_threshold
        self.critical_threshold = critical_threshold
        self.min_samples = min_samples

        self._detector = UnifiedDriftDetector(
            warning_threshold=warning_threshold,
            critical_threshold=critical_threshold,
        )

        # Reference data storage
        self._reference_data: dict[str, npt.NDArray[Any]] = {}
        self._reference_stats: dict[str, dict[str, Any]] = {}

    def set_reference(
        self,
        feature_name: str,
        data: npt.NDArray[Any],
        data_type: DataType | None = None,
    ) -> dict[str, Any]:
        """Set reference distribution for a feature.

        Args:
            feature_name: Name of the feature.
            data: Reference data array.
            data_type: Optional data type (inferred if not provided).

        Returns:
            Statistics computed from reference data.
        """
        data = np.asarray(data)

        if len(data) < self.min_samples:
            raise InsufficientDataError(self.min_samples, len(data))

        # Infer data type if not provided
        if data_type is None:
            data_type = DataType.infer(data)

        # Update feature definition if it exists
        if feature_name in self.features:
            feature = self.features[feature_name]
            # Create new Feature with updated type since Feature is frozen
            self.features[feature_name] = Feature(
                name=feature.name,
                data_type=data_type,
                description=feature.description,
                importance=feature.importance,
            )
        else:
            self.features[feature_name] = Feature(name=feature_name, data_type=data_type)

        self._reference_data[feature_name] = data

        # Compute and store statistics
        if data_type == DataType.NUMERIC:
            stats = compute_statistics(data)
        else:
            unique, counts = np.unique(data, return_counts=True)
            stats = {
                "categories": [str(u) for u in unique],
                "counts": counts.tolist(),
                "n": len(data),
            }

        stats["data_type"] = data_type.value
        self._reference_stats[feature_name] = stats

        return stats

    def set_reference_from_dict(
        self,
        data: dict[str, npt.NDArray[Any]],
        data_types: dict[str, DataType] | None = None,
    ) -> dict[str, dict[str, Any]]:
        """Set reference distributions for multiple features.

        Args:
            data: Dict mapping feature names to data arrays.
            data_types: Optional dict of data types.

        Returns:
            Dict mapping feature names to their statistics.
        """
        data_types = data_types or {}
        all_stats = {}

        for name, arr in data.items():
            stats = self.set_reference(name, arr, data_types.get(name))
            all_stats[name] = stats

        return all_stats

    def check_drift(
        self,
        feature_name: str,
        current_data: npt.NDArray[Any],
    ) -> DriftResult:
        """Check drift for a single feature.

        Args:
            feature_name: Name of the feature to check.
            current_data: Current data samples.

        Returns:
            DriftResult for the feature.

        Raises:
            ReferenceDataNotFoundError: If reference data not set.
            InsufficientDataError: If not enough samples.
        """
        if feature_name not in self._reference_data:
            raise ReferenceDataNotFoundError(self.model_id)

        current_data = np.asarray(current_data)
        if len(current_data) < self.min_samples:
            raise InsufficientDataError(self.min_samples, len(current_data))

        reference = self._reference_data[feature_name]
        data_type = None

        if feature_name in self.features:
            data_type = self.features[feature_name].data_type

        return self._detector.detect(
            reference=reference,
            current=current_data,
            feature_name=feature_name,
            data_type=data_type,
        )

    def check_all_drift(
        self,
        current_data: dict[str, npt.NDArray[Any]],
    ) -> list[DriftResult]:
        """Check drift for all features with reference data.

        Args:
            current_data: Dict mapping feature names to current data.

        Returns:
            List of DriftResults for features that could be checked.
        """
        results = []

        for feature_name, data in current_data.items():
            if feature_name not in self._reference_data:
                continue

            try:
                result = self.check_drift(feature_name, data)
                results.append(result)
            except InsufficientDataError:
                # Skip features with insufficient data
                continue

        return results

    def get_reference_stats(self) -> dict[str, dict[str, Any]]:
        """Get statistics for all reference datasets.

        Returns:
            Dict mapping feature names to their statistics.
        """
        return self._reference_stats.copy()

    def export_reference_dataset(self) -> ReferenceDataset:
        """Export current reference data as a ReferenceDataset.

        Returns:
            ReferenceDataset containing all reference statistics.
        """
        n_samples = 0
        for data in self._reference_data.values():
            n_samples = max(n_samples, len(data))

        return ReferenceDataset(
            model_id=self.model_id,
            created_at=datetime.utcnow(),
            n_samples=n_samples,
            feature_statistics=self._reference_stats,
        )

    def import_reference_dataset(self, dataset: ReferenceDataset) -> None:
        """Import reference statistics from a ReferenceDataset.

        Note: This only imports statistics, not raw data.
        For drift detection, you'll need raw reference data.

        Args:
            dataset: ReferenceDataset to import.
        """
        self._reference_stats = dataset.feature_statistics.copy()

    def get_overall_status(self, results: list[DriftResult]) -> DriftStatus:
        """Get overall drift status from multiple results.

        Args:
            results: List of DriftResults.

        Returns:
            Most severe status found.
        """
        return self._detector.compute_aggregate_status(results)

    def get_overall_score(
        self,
        results: list[DriftResult],
        method: str = "max",
    ) -> float:
        """Get aggregate drift score from multiple results.

        Args:
            results: List of DriftResults.
            method: Aggregation method ('max', 'mean').

        Returns:
            Aggregate drift score.
        """
        feature_weights = {
            f.name: f.importance
            for f in self.features.values()
            if f.importance is not None
        }

        if feature_weights:
            return self._detector.compute_aggregate_score(
                results, "weighted_mean", feature_weights
            )
        return self._detector.compute_aggregate_score(results, method)

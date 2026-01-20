"""Prediction distribution monitoring."""

from datetime import datetime
from typing import Any

import numpy as np
import numpy.typing as npt

from sentinel.core.models import DriftResult
from sentinel.core.types import DataType, DriftStatus
from sentinel.drift.detector import UnifiedDriftDetector
from sentinel.drift.utils import compute_statistics
from sentinel.exceptions import InsufficientDataError, ReferenceDataNotFoundError


class PredictionMonitor:
    """Monitor for tracking drift in model predictions.

    Tracks both prediction values (for regression) and prediction
    probabilities (for classification) to detect output distribution shifts.
    """

    def __init__(
        self,
        model_id: str,
        prediction_type: str = "classification",
        warning_threshold: float = 0.1,
        critical_threshold: float = 0.2,
        min_samples: int = 100,
        n_classes: int | None = None,
    ) -> None:
        """Initialize prediction monitor.

        Args:
            model_id: ID of the model being monitored.
            prediction_type: Type of predictions ('classification' or 'regression').
            warning_threshold: Threshold for warning status.
            critical_threshold: Threshold for critical status.
            min_samples: Minimum samples required for drift detection.
            n_classes: Number of classes for classification (optional).
        """
        self.model_id = model_id
        self.prediction_type = prediction_type
        self.warning_threshold = warning_threshold
        self.critical_threshold = critical_threshold
        self.min_samples = min_samples
        self.n_classes = n_classes

        self._detector = UnifiedDriftDetector(
            warning_threshold=warning_threshold,
            critical_threshold=critical_threshold,
        )

        # Reference data
        self._reference_predictions: npt.NDArray[Any] | None = None
        self._reference_probas: npt.NDArray[Any] | None = None
        self._reference_stats: dict[str, Any] = {}

    def set_reference_predictions(
        self,
        predictions: npt.NDArray[Any],
    ) -> dict[str, Any]:
        """Set reference prediction distribution.

        Args:
            predictions: Array of prediction values.

        Returns:
            Statistics computed from predictions.
        """
        predictions = np.asarray(predictions)

        if len(predictions) < self.min_samples:
            raise InsufficientDataError(self.min_samples, len(predictions))

        self._reference_predictions = predictions

        if self.prediction_type == "regression":
            stats = compute_statistics(predictions)
        else:
            unique, counts = np.unique(predictions, return_counts=True)
            total = counts.sum()
            stats = {
                "classes": [str(u) for u in unique],
                "counts": counts.tolist(),
                "proportions": (counts / total).tolist(),
                "n": len(predictions),
            }
            if self.n_classes is None:
                self.n_classes = len(unique)

        self._reference_stats["predictions"] = stats
        return stats

    def set_reference_probabilities(
        self,
        probas: npt.NDArray[Any],
    ) -> dict[str, Any]:
        """Set reference probability distribution for classification.

        Args:
            probas: Array of prediction probabilities (n_samples, n_classes).

        Returns:
            Statistics computed from probabilities.
        """
        probas = np.asarray(probas)

        if len(probas) < self.min_samples:
            raise InsufficientDataError(self.min_samples, len(probas))

        self._reference_probas = probas

        # Compute statistics per class
        if probas.ndim == 2:
            stats = {
                "n_classes": probas.shape[1],
                "n_samples": probas.shape[0],
            }
            for i in range(probas.shape[1]):
                class_stats = compute_statistics(probas[:, i])
                stats[f"class_{i}"] = class_stats
        else:
            # Binary classification with single probability
            stats = compute_statistics(probas)
            stats["n_samples"] = len(probas)

        self._reference_stats["probabilities"] = stats
        return stats

    def check_prediction_drift(
        self,
        current_predictions: npt.NDArray[Any],
    ) -> DriftResult:
        """Check drift in prediction distribution.

        Args:
            current_predictions: Current prediction values.

        Returns:
            DriftResult for predictions.
        """
        if self._reference_predictions is None:
            raise ReferenceDataNotFoundError(self.model_id)

        current = np.asarray(current_predictions)
        if len(current) < self.min_samples:
            raise InsufficientDataError(self.min_samples, len(current))

        data_type = (
            DataType.NUMERIC
            if self.prediction_type == "regression"
            else DataType.CATEGORICAL
        )

        return self._detector.detect(
            reference=self._reference_predictions,
            current=current,
            feature_name="prediction",
            data_type=data_type,
        )

    def check_probability_drift(
        self,
        current_probas: npt.NDArray[Any],
    ) -> list[DriftResult]:
        """Check drift in prediction probabilities.

        Args:
            current_probas: Current probability values.

        Returns:
            List of DriftResults, one per class.
        """
        if self._reference_probas is None:
            raise ReferenceDataNotFoundError(self.model_id)

        current = np.asarray(current_probas)
        if len(current) < self.min_samples:
            raise InsufficientDataError(self.min_samples, len(current))

        results = []

        if current.ndim == 2 and self._reference_probas.ndim == 2:
            n_classes = min(current.shape[1], self._reference_probas.shape[1])
            for i in range(n_classes):
                result = self._detector.detect(
                    reference=self._reference_probas[:, i],
                    current=current[:, i],
                    feature_name=f"proba_class_{i}",
                    data_type=DataType.NUMERIC,
                )
                results.append(result)
        else:
            # Single probability (binary)
            ref = self._reference_probas.flatten()
            cur = current.flatten()
            result = self._detector.detect(
                reference=ref,
                current=cur,
                feature_name="proba",
                data_type=DataType.NUMERIC,
            )
            results.append(result)

        return results

    def check_all_drift(
        self,
        current_predictions: npt.NDArray[Any] | None = None,
        current_probas: npt.NDArray[Any] | None = None,
    ) -> list[DriftResult]:
        """Check drift for all available prediction metrics.

        Args:
            current_predictions: Current prediction values.
            current_probas: Current probability values.

        Returns:
            List of all DriftResults.
        """
        results = []

        if current_predictions is not None and self._reference_predictions is not None:
            try:
                pred_result = self.check_prediction_drift(current_predictions)
                results.append(pred_result)
            except InsufficientDataError:
                pass

        if current_probas is not None and self._reference_probas is not None:
            try:
                proba_results = self.check_probability_drift(current_probas)
                results.extend(proba_results)
            except InsufficientDataError:
                pass

        return results

    def get_reference_stats(self) -> dict[str, Any]:
        """Get reference statistics.

        Returns:
            Dictionary of reference statistics.
        """
        return self._reference_stats.copy()

    def get_overall_status(self, results: list[DriftResult]) -> DriftStatus:
        """Get overall drift status.

        Args:
            results: List of DriftResults.

        Returns:
            Most severe status found.
        """
        return self._detector.compute_aggregate_status(results)

    def get_overall_score(self, results: list[DriftResult]) -> float:
        """Get aggregate drift score.

        Args:
            results: List of DriftResults.

        Returns:
            Aggregate drift score.
        """
        return self._detector.compute_aggregate_score(results, "max")

"""Unit tests for feature monitor."""

import numpy as np
import pytest

from sentinel.core.models import Feature
from sentinel.core.types import DataType, DriftStatus
from sentinel.exceptions import InsufficientDataError, ReferenceDataNotFoundError
from sentinel.monitor.feature_monitor import FeatureMonitor


class TestFeatureMonitor:
    """Tests for FeatureMonitor."""

    def test_set_reference_single_feature(
        self,
        reference_numeric_data: np.ndarray,
    ) -> None:
        """Test setting reference for a single feature."""
        monitor = FeatureMonitor(
            model_id="test-model",
            features=[Feature(name="age", data_type=DataType.NUMERIC)],
            min_samples=10,
        )

        stats = monitor.set_reference("age", reference_numeric_data)

        assert "mean" in stats
        assert "std" in stats
        assert stats["data_type"] == "numeric"

    def test_set_reference_multiple_features(
        self,
        reference_numeric_data: np.ndarray,
        reference_categorical_data: np.ndarray,
    ) -> None:
        """Test setting reference for multiple features."""
        monitor = FeatureMonitor(
            model_id="test-model",
            features=[],
            min_samples=10,
        )

        all_stats = monitor.set_reference_from_dict({
            "numeric_feature": reference_numeric_data,
            "cat_feature": reference_categorical_data,
        })

        assert "numeric_feature" in all_stats
        assert "cat_feature" in all_stats

    def test_check_drift_no_reference_raises_error(self) -> None:
        """Test that checking drift without reference raises error."""
        monitor = FeatureMonitor(
            model_id="test-model",
            features=[],
            min_samples=10,
        )

        with pytest.raises(ReferenceDataNotFoundError):
            monitor.check_drift("feature", np.array([1, 2, 3] * 10))

    def test_check_drift_insufficient_samples_raises_error(
        self,
        reference_numeric_data: np.ndarray,
    ) -> None:
        """Test that insufficient samples raises error."""
        monitor = FeatureMonitor(
            model_id="test-model",
            features=[],
            min_samples=100,
        )

        monitor.set_reference("feature", reference_numeric_data)

        with pytest.raises(InsufficientDataError):
            monitor.check_drift("feature", np.array([1, 2, 3]))

    def test_check_drift_no_drift(
        self,
        reference_numeric_data: np.ndarray,
        current_numeric_data_no_drift: np.ndarray,
    ) -> None:
        """Test drift check with no drift."""
        monitor = FeatureMonitor(
            model_id="test-model",
            features=[],
            min_samples=10,
        )

        monitor.set_reference("feature", reference_numeric_data)
        result = monitor.check_drift("feature", current_numeric_data_no_drift)

        assert result.status == DriftStatus.NO_DRIFT

    def test_check_drift_with_drift(
        self,
        reference_numeric_data: np.ndarray,
        current_numeric_data_with_drift: np.ndarray,
    ) -> None:
        """Test drift check with actual drift."""
        monitor = FeatureMonitor(
            model_id="test-model",
            features=[],
            min_samples=10,
        )

        monitor.set_reference("feature", reference_numeric_data)
        result = monitor.check_drift("feature", current_numeric_data_with_drift)

        assert result.status in (DriftStatus.WARNING, DriftStatus.CRITICAL)

    def test_check_all_drift(
        self,
        reference_numeric_data: np.ndarray,
        current_numeric_data_no_drift: np.ndarray,
        reference_categorical_data: np.ndarray,
        current_categorical_data_with_drift: np.ndarray,
    ) -> None:
        """Test checking drift for all features."""
        monitor = FeatureMonitor(
            model_id="test-model",
            features=[],
            min_samples=10,
        )

        monitor.set_reference_from_dict({
            "numeric": reference_numeric_data,
            "categorical": reference_categorical_data,
        })

        results = monitor.check_all_drift({
            "numeric": current_numeric_data_no_drift,
            "categorical": current_categorical_data_with_drift,
        })

        assert len(results) == 2

        # Find results by feature name
        numeric_result = next(r for r in results if r.feature_name == "numeric")
        cat_result = next(r for r in results if r.feature_name == "categorical")

        assert numeric_result.status == DriftStatus.NO_DRIFT
        assert cat_result.status in (DriftStatus.WARNING, DriftStatus.CRITICAL)

    def test_overall_status(
        self,
        reference_numeric_data: np.ndarray,
        current_numeric_data_with_drift: np.ndarray,
    ) -> None:
        """Test overall status computation."""
        monitor = FeatureMonitor(
            model_id="test-model",
            features=[],
            min_samples=10,
        )

        monitor.set_reference("feature", reference_numeric_data)
        results = [monitor.check_drift("feature", current_numeric_data_with_drift)]

        status = monitor.get_overall_status(results)
        assert status in (DriftStatus.WARNING, DriftStatus.CRITICAL)

    def test_export_reference_dataset(
        self,
        reference_numeric_data: np.ndarray,
    ) -> None:
        """Test exporting reference dataset."""
        monitor = FeatureMonitor(
            model_id="test-model",
            features=[],
            min_samples=10,
        )

        monitor.set_reference("feature", reference_numeric_data)
        dataset = monitor.export_reference_dataset()

        assert dataset.model_id == "test-model"
        assert dataset.n_samples == len(reference_numeric_data)
        assert "feature" in dataset.feature_statistics

"""Unit tests for KS test drift detector."""

import numpy as np
import pytest

from sentinel.core.types import DriftStatus
from sentinel.drift.ks_test import KSTestDetector


class TestKSTestDetector:
    """Tests for KSTestDetector."""

    def test_no_drift_same_distribution(
        self,
        reference_numeric_data: np.ndarray,
        current_numeric_data_no_drift: np.ndarray,
    ) -> None:
        """Test that identical distributions show no drift."""
        detector = KSTestDetector()
        result = detector.detect(
            reference_numeric_data,
            current_numeric_data_no_drift,
            "test_feature",
        )

        assert result.feature_name == "test_feature"
        assert result.detector_type == "ks_test"
        assert result.status == DriftStatus.NO_DRIFT
        assert result.p_value is not None
        assert result.p_value > 0.05  # Not statistically significant

    def test_drift_detected_different_distribution(
        self,
        reference_numeric_data: np.ndarray,
        current_numeric_data_with_drift: np.ndarray,
    ) -> None:
        """Test that different distributions are detected as drift."""
        detector = KSTestDetector()
        result = detector.detect(
            reference_numeric_data,
            current_numeric_data_with_drift,
            "test_feature",
        )

        assert result.status in (DriftStatus.WARNING, DriftStatus.CRITICAL)
        assert result.p_value is not None
        assert result.p_value < 0.05  # Statistically significant
        assert result.drift_score > 0.1

    def test_custom_thresholds(
        self,
        reference_numeric_data: np.ndarray,
    ) -> None:
        """Test custom threshold configuration."""
        detector = KSTestDetector(
            warning_threshold=0.05,
            critical_threshold=0.1,
        )

        # Create moderate drift
        np.random.seed(45)
        current = np.random.normal(loc=0.5, scale=1, size=1000)

        result = detector.detect(reference_numeric_data, current, "feature")

        assert result.threshold_warning == 0.05
        assert result.threshold_critical == 0.1

    def test_metadata_included(
        self,
        reference_numeric_data: np.ndarray,
        current_numeric_data_no_drift: np.ndarray,
    ) -> None:
        """Test that metadata is included in result."""
        detector = KSTestDetector()
        result = detector.detect(
            reference_numeric_data,
            current_numeric_data_no_drift,
            "feature",
        )

        assert "n_reference" in result.metadata
        assert "n_current" in result.metadata
        assert "ref_mean" in result.metadata
        assert "cur_mean" in result.metadata

    def test_insufficient_samples_raises_error(self) -> None:
        """Test that insufficient samples raises error."""
        detector = KSTestDetector()

        with pytest.raises(ValueError, match="insufficient samples"):
            detector.detect(
                np.array([1, 2, 3]),  # Too few samples
                np.array([1, 2, 3, 4, 5]),
                "feature",
            )

    def test_handles_nan_values(
        self,
        reference_numeric_data: np.ndarray,
    ) -> None:
        """Test that NaN values are handled."""
        detector = KSTestDetector()

        # Add some NaN values
        current = reference_numeric_data.copy()
        current[:10] = np.nan

        result = detector.detect(reference_numeric_data, current, "feature")

        # Should still work with cleaned data
        assert result.metadata["n_current"] == len(reference_numeric_data) - 10

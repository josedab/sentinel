"""Unit tests for PSI drift detector."""

import numpy as np
import pytest

from sentinel.core.types import DriftStatus
from sentinel.drift.psi import PSIDetector


class TestPSIDetector:
    """Tests for PSIDetector."""

    def test_no_drift_same_distribution(
        self,
        reference_numeric_data: np.ndarray,
        current_numeric_data_no_drift: np.ndarray,
    ) -> None:
        """Test that identical distributions show no drift."""
        detector = PSIDetector()
        result = detector.detect(
            reference_numeric_data,
            current_numeric_data_no_drift,
            "test_feature",
        )

        assert result.feature_name == "test_feature"
        assert result.detector_type == "psi"
        assert result.status == DriftStatus.NO_DRIFT
        assert result.drift_score < 0.1

    def test_drift_detected_different_distribution(
        self,
        reference_numeric_data: np.ndarray,
        current_numeric_data_with_drift: np.ndarray,
    ) -> None:
        """Test that different distributions are detected."""
        detector = PSIDetector()
        result = detector.detect(
            reference_numeric_data,
            current_numeric_data_with_drift,
            "test_feature",
        )

        assert result.status in (DriftStatus.WARNING, DriftStatus.CRITICAL)
        assert result.drift_score > 0.1

    def test_categorical_no_drift(
        self,
        reference_categorical_data: np.ndarray,
        current_categorical_data_no_drift: np.ndarray,
    ) -> None:
        """Test categorical data with no drift."""
        detector = PSIDetector()
        result = detector.detect(
            reference_categorical_data,
            current_categorical_data_no_drift,
            "category_feature",
        )

        assert result.status == DriftStatus.NO_DRIFT

    def test_categorical_with_drift(
        self,
        reference_categorical_data: np.ndarray,
        current_categorical_data_with_drift: np.ndarray,
    ) -> None:
        """Test categorical data with drift."""
        detector = PSIDetector()
        result = detector.detect(
            reference_categorical_data,
            current_categorical_data_with_drift,
            "category_feature",
        )

        assert result.status in (DriftStatus.WARNING, DriftStatus.CRITICAL)

    def test_psi_thresholds(self) -> None:
        """Test standard PSI thresholds."""
        detector = PSIDetector(
            warning_threshold=0.1,
            critical_threshold=0.2,
        )

        np.random.seed(42)
        reference = np.random.normal(0, 1, 1000)

        # No drift
        np.random.seed(43)
        current = np.random.normal(0, 1, 1000)
        result = detector.detect(reference, current, "feature")
        assert result.drift_score < 0.1

        # Create moderate drift
        np.random.seed(44)
        current = np.random.normal(0.5, 1.2, 1000)
        result = detector.detect(reference, current, "feature")
        assert result.drift_score >= 0.05  # Some drift

    def test_bin_contributions_in_metadata(
        self,
        reference_numeric_data: np.ndarray,
        current_numeric_data_with_drift: np.ndarray,
    ) -> None:
        """Test that bin contributions are included."""
        detector = PSIDetector(n_bins=10)
        result = detector.detect(
            reference_numeric_data,
            current_numeric_data_with_drift,
            "feature",
        )

        assert "bin_contributions" in result.metadata
        assert "n_bins" in result.metadata
        assert result.metadata["n_bins"] >= 2

    def test_custom_bins(
        self,
        reference_numeric_data: np.ndarray,
        current_numeric_data_no_drift: np.ndarray,
    ) -> None:
        """Test custom number of bins."""
        detector = PSIDetector(n_bins=20)
        result = detector.detect(
            reference_numeric_data,
            current_numeric_data_no_drift,
            "feature",
        )

        # With 20 bins and unique values, we should see close to 20
        assert result.metadata["n_bins"] > 5

"""Unit tests for JS divergence drift detector."""

import numpy as np
import pytest

from sentinel.core.types import DriftStatus
from sentinel.drift.js_divergence import JSDivergenceDetector


class TestJSDivergenceDetector:
    """Tests for JSDivergenceDetector."""

    def test_identical_distributions_zero_divergence(self) -> None:
        """Test that identical distributions have near-zero divergence."""
        detector = JSDivergenceDetector()

        np.random.seed(42)
        data = np.random.normal(0, 1, 1000)

        result = detector.detect(data, data.copy(), "feature")

        # Should be very close to zero
        assert result.drift_score < 0.01
        assert result.status == DriftStatus.NO_DRIFT

    def test_different_distributions_high_divergence(
        self,
        reference_numeric_data: np.ndarray,
        current_numeric_data_with_drift: np.ndarray,
    ) -> None:
        """Test that different distributions have high divergence."""
        detector = JSDivergenceDetector()
        result = detector.detect(
            reference_numeric_data,
            current_numeric_data_with_drift,
            "feature",
        )

        assert result.drift_score > 0.05
        assert result.status in (DriftStatus.WARNING, DriftStatus.CRITICAL)

    def test_js_divergence_bounded(self) -> None:
        """Test that JS divergence is bounded between 0 and 1."""
        detector = JSDivergenceDetector()

        # Completely different distributions
        np.random.seed(42)
        reference = np.random.normal(0, 1, 1000)
        current = np.random.normal(10, 0.1, 1000)  # Very different

        result = detector.detect(reference, current, "feature")

        assert 0 <= result.drift_score <= 1

    def test_symmetric(self) -> None:
        """Test that JS divergence is symmetric."""
        detector = JSDivergenceDetector()

        np.random.seed(42)
        data1 = np.random.normal(0, 1, 1000)
        np.random.seed(43)
        data2 = np.random.normal(1, 1, 1000)

        result1 = detector.detect(data1, data2, "feature")
        result2 = detector.detect(data2, data1, "feature")

        # Should be approximately equal
        assert abs(result1.drift_score - result2.drift_score) < 0.05

    def test_categorical_data(
        self,
        reference_categorical_data: np.ndarray,
        current_categorical_data_with_drift: np.ndarray,
    ) -> None:
        """Test JS divergence on categorical data."""
        detector = JSDivergenceDetector()
        result = detector.detect(
            reference_categorical_data,
            current_categorical_data_with_drift,
            "category",
        )

        assert result.drift_score > 0.05

    def test_custom_bins(
        self,
        reference_numeric_data: np.ndarray,
        current_numeric_data_no_drift: np.ndarray,
    ) -> None:
        """Test custom number of bins."""
        detector = JSDivergenceDetector(n_bins=50)
        result = detector.detect(
            reference_numeric_data,
            current_numeric_data_no_drift,
            "feature",
        )

        assert result.metadata["n_bins"] == 50

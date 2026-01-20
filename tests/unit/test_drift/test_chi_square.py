"""Unit tests for Chi-square drift detector."""

import numpy as np
import pytest

from sentinel.core.types import DriftStatus
from sentinel.drift.chi_square import ChiSquareDetector


class TestChiSquareDetector:
    """Tests for ChiSquareDetector."""

    def test_no_drift_same_distribution(
        self,
        reference_categorical_data: np.ndarray,
        current_categorical_data_no_drift: np.ndarray,
    ) -> None:
        """Test that identical distributions show no drift."""
        detector = ChiSquareDetector()
        result = detector.detect(
            reference_categorical_data,
            current_categorical_data_no_drift,
            "test_feature",
        )

        assert result.feature_name == "test_feature"
        assert result.detector_type == "chi_square"
        assert result.status == DriftStatus.NO_DRIFT
        assert result.p_value is not None
        assert result.p_value > 0.05  # Not statistically significant

    def test_drift_detected_different_distribution(
        self,
        reference_categorical_data: np.ndarray,
        current_categorical_data_with_drift: np.ndarray,
    ) -> None:
        """Test that different distributions are detected as drift."""
        detector = ChiSquareDetector()
        result = detector.detect(
            reference_categorical_data,
            current_categorical_data_with_drift,
            "test_feature",
        )

        assert result.status in (DriftStatus.WARNING, DriftStatus.CRITICAL)
        assert result.p_value is not None
        assert result.p_value < 0.05  # Statistically significant
        assert result.drift_score > 0.1

    def test_custom_thresholds(
        self,
        reference_categorical_data: np.ndarray,
    ) -> None:
        """Test custom threshold configuration."""
        detector = ChiSquareDetector(
            warning_threshold=0.05,
            critical_threshold=0.1,
        )

        # Create moderate drift
        np.random.seed(45)
        categories = ["A", "B", "C", "D"]
        current = np.random.choice(categories, size=1000, p=[0.35, 0.25, 0.25, 0.15])

        result = detector.detect(reference_categorical_data, current, "feature")

        assert result.threshold_warning == 0.05
        assert result.threshold_critical == 0.1

    def test_custom_alpha(
        self,
        reference_categorical_data: np.ndarray,
        current_categorical_data_no_drift: np.ndarray,
    ) -> None:
        """Test custom significance level configuration."""
        detector = ChiSquareDetector(alpha=0.01)
        result = detector.detect(
            reference_categorical_data,
            current_categorical_data_no_drift,
            "feature",
        )

        assert result.metadata["alpha"] == 0.01

    def test_metadata_included(
        self,
        reference_categorical_data: np.ndarray,
        current_categorical_data_no_drift: np.ndarray,
    ) -> None:
        """Test that metadata is included in result."""
        detector = ChiSquareDetector()
        result = detector.detect(
            reference_categorical_data,
            current_categorical_data_no_drift,
            "feature",
        )

        assert "n_reference" in result.metadata
        assert "n_current" in result.metadata
        assert "n_categories" in result.metadata
        assert "degrees_of_freedom" in result.metadata
        assert "alpha" in result.metadata
        assert "significant" in result.metadata
        assert "ref_distribution" in result.metadata
        assert "cur_distribution" in result.metadata

    def test_single_category_returns_no_drift(self) -> None:
        """Test that single category data returns no drift."""
        detector = ChiSquareDetector()

        reference = np.array(["A"] * 100)
        current = np.array(["A"] * 50)

        result = detector.detect(reference, current, "feature")

        # With only one category, chi-square cannot be computed meaningfully
        assert result.drift_score == 0.0
        assert result.p_value == 1.0
        assert "warning" in result.metadata

    def test_two_categories(self) -> None:
        """Test with exactly two categories (binary)."""
        detector = ChiSquareDetector()

        np.random.seed(42)
        reference = np.random.choice(["Yes", "No"], size=1000, p=[0.7, 0.3])
        current = np.random.choice(["Yes", "No"], size=500, p=[0.7, 0.3])

        result = detector.detect(reference, current, "feature")

        assert result.metadata["n_categories"] == 2
        assert result.metadata["degrees_of_freedom"] == 1

    def test_new_category_in_current(self) -> None:
        """Test handling of new category appearing in current data."""
        detector = ChiSquareDetector()

        np.random.seed(42)
        reference = np.random.choice(["A", "B", "C"], size=1000, p=[0.5, 0.3, 0.2])
        # Current has a new category D
        current = np.random.choice(["A", "B", "C", "D"], size=500, p=[0.4, 0.2, 0.2, 0.2])

        result = detector.detect(reference, current, "feature")

        # Should detect drift due to new category
        assert result.metadata["n_categories"] == 4
        assert "D" in result.metadata["cur_distribution"]

    def test_missing_category_in_current(self) -> None:
        """Test handling of category missing from current data."""
        detector = ChiSquareDetector()

        np.random.seed(42)
        reference = np.random.choice(["A", "B", "C", "D"], size=1000, p=[0.4, 0.3, 0.2, 0.1])
        # Current is missing category D
        current = np.random.choice(["A", "B", "C"], size=500, p=[0.5, 0.3, 0.2])

        result = detector.detect(reference, current, "feature")

        # Should handle missing category
        assert result.metadata["n_categories"] == 4

    def test_low_frequency_warning(self) -> None:
        """Test that low expected frequencies are flagged."""
        detector = ChiSquareDetector(min_expected_freq=5.0)

        # Create data with very rare category
        np.random.seed(42)
        reference = np.array(["A"] * 990 + ["B"] * 10)
        current = np.array(["A"] * 95 + ["B"] * 5)

        result = detector.detect(reference, current, "feature")

        # Should track low frequency categories
        assert "low_freq_categories" in result.metadata

    def test_boolean_data(self) -> None:
        """Test with boolean categorical data."""
        detector = ChiSquareDetector()

        np.random.seed(42)
        reference = np.random.choice([True, False], size=1000, p=[0.6, 0.4])
        np.random.seed(42)  # Same seed to produce identical distribution
        current = np.random.choice([True, False], size=1000, p=[0.6, 0.4])

        result = detector.detect(reference, current, "feature")

        assert result.detector_type == "chi_square"
        assert result.status == DriftStatus.NO_DRIFT

    def test_integer_categories(self) -> None:
        """Test with integer categorical data."""
        detector = ChiSquareDetector()

        np.random.seed(42)
        reference = np.random.choice([1, 2, 3, 4], size=1000, p=[0.4, 0.3, 0.2, 0.1])
        current = np.random.choice([1, 2, 3, 4], size=500, p=[0.4, 0.3, 0.2, 0.1])

        result = detector.detect(reference, current, "feature")

        assert result.detector_type == "chi_square"
        assert result.metadata["n_categories"] == 4

    def test_extreme_drift_detection(self) -> None:
        """Test detection of extreme distribution shift."""
        detector = ChiSquareDetector()

        # Complete distribution reversal
        reference = np.array(["A"] * 900 + ["B"] * 100)
        current = np.array(["A"] * 100 + ["B"] * 900)

        result = detector.detect(reference, current, "feature")

        assert result.status == DriftStatus.CRITICAL
        assert result.drift_score > 0.9  # Very high drift score
        assert result.p_value < 0.001  # Highly significant

    def test_statistic_is_chi_square_value(
        self,
        reference_categorical_data: np.ndarray,
        current_categorical_data_with_drift: np.ndarray,
    ) -> None:
        """Test that statistic contains the chi-square test statistic."""
        detector = ChiSquareDetector()
        result = detector.detect(
            reference_categorical_data,
            current_categorical_data_with_drift,
            "feature",
        )

        # The statistic should be positive
        assert result.statistic is not None
        assert result.statistic > 0

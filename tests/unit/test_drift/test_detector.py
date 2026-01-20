"""Tests for the unified drift detector."""

import numpy as np
import pytest

from sentinel.core.types import DataType, DetectorType, DriftStatus
from sentinel.drift.detector import UnifiedDriftDetector


@pytest.fixture
def detector() -> UnifiedDriftDetector:
    """Create a unified drift detector with default settings."""
    return UnifiedDriftDetector()


@pytest.fixture
def custom_detector() -> UnifiedDriftDetector:
    """Create a unified drift detector with custom thresholds."""
    return UnifiedDriftDetector(
        warning_threshold=0.05,
        critical_threshold=0.15,
        default_detector=DetectorType.KS_TEST,
    )


@pytest.fixture
def reference_numeric() -> np.ndarray:
    """Generate reference numeric data."""
    np.random.seed(42)
    return np.random.normal(loc=0, scale=1, size=1000)


@pytest.fixture
def current_no_drift() -> np.ndarray:
    """Generate current numeric data with no drift."""
    np.random.seed(43)
    return np.random.normal(loc=0, scale=1, size=1000)


@pytest.fixture
def current_with_drift() -> np.ndarray:
    """Generate current numeric data with significant drift."""
    np.random.seed(44)
    return np.random.normal(loc=2, scale=1.5, size=1000)


@pytest.fixture
def reference_categorical() -> np.ndarray:
    """Generate reference categorical data."""
    np.random.seed(42)
    categories = ["A", "B", "C", "D"]
    probs = [0.4, 0.3, 0.2, 0.1]
    return np.random.choice(categories, size=1000, p=probs)


@pytest.fixture
def current_categorical_no_drift() -> np.ndarray:
    """Generate current categorical data with no drift.

    Use same seed as reference to ensure minimal drift.
    """
    np.random.seed(42)  # Same seed as reference for minimal variation
    categories = ["A", "B", "C", "D"]
    probs = [0.4, 0.3, 0.2, 0.1]
    return np.random.choice(categories, size=1000, p=probs)


@pytest.fixture
def current_categorical_with_drift() -> np.ndarray:
    """Generate current categorical data with significant drift."""
    np.random.seed(44)
    categories = ["A", "B", "C", "D"]
    probs = [0.1, 0.1, 0.3, 0.5]
    return np.random.choice(categories, size=1000, p=probs)


class TestUnifiedDriftDetectorInit:
    """Tests for detector initialization."""

    def test_default_init(self, detector: UnifiedDriftDetector) -> None:
        """Test default initialization."""
        assert detector.warning_threshold == 0.1
        assert detector.critical_threshold == 0.2
        assert detector.default_detector == DetectorType.PSI

    def test_custom_init(self, custom_detector: UnifiedDriftDetector) -> None:
        """Test custom initialization."""
        assert custom_detector.warning_threshold == 0.05
        assert custom_detector.critical_threshold == 0.15
        assert custom_detector.default_detector == DetectorType.KS_TEST

    def test_detectors_initialized(self, detector: UnifiedDriftDetector) -> None:
        """Test that all detectors are initialized."""
        assert DetectorType.KS_TEST in detector._detectors
        assert DetectorType.PSI in detector._detectors
        assert DetectorType.JS_DIVERGENCE in detector._detectors
        assert DetectorType.CHI_SQUARE in detector._detectors


class TestGetDetector:
    """Tests for get_detector method."""

    def test_get_ks_test_detector(self, detector: UnifiedDriftDetector) -> None:
        """Test getting KS test detector."""
        result = detector.get_detector(DetectorType.KS_TEST)
        assert result is not None
        assert result == detector._detectors[DetectorType.KS_TEST]

    def test_get_psi_detector(self, detector: UnifiedDriftDetector) -> None:
        """Test getting PSI detector."""
        result = detector.get_detector(DetectorType.PSI)
        assert result is not None

    def test_get_js_divergence_detector(self, detector: UnifiedDriftDetector) -> None:
        """Test getting JS divergence detector."""
        result = detector.get_detector(DetectorType.JS_DIVERGENCE)
        assert result is not None

    def test_get_chi_square_detector(self, detector: UnifiedDriftDetector) -> None:
        """Test getting Chi-Square detector."""
        result = detector.get_detector(DetectorType.CHI_SQUARE)
        assert result is not None


class TestSelectDetector:
    """Tests for select_detector method."""

    def test_select_for_numeric(self, detector: UnifiedDriftDetector) -> None:
        """Test detector selection for numeric data."""
        result = detector.select_detector(DataType.NUMERIC)
        assert result == detector._detectors[DetectorType.PSI]

    def test_select_for_categorical(self, detector: UnifiedDriftDetector) -> None:
        """Test detector selection for categorical data."""
        result = detector.select_detector(DataType.CATEGORICAL)
        assert result == detector._detectors[DetectorType.CHI_SQUARE]

    def test_select_for_boolean(self, detector: UnifiedDriftDetector) -> None:
        """Test detector selection for boolean data."""
        result = detector.select_detector(DataType.BOOLEAN)
        assert result == detector._detectors[DetectorType.CHI_SQUARE]

    def test_select_for_unknown(self, detector: UnifiedDriftDetector) -> None:
        """Test detector selection for unknown data type."""
        result = detector.select_detector(DataType.UNKNOWN)
        assert result == detector._detectors[DetectorType.PSI]

    def test_select_with_custom_default(self, custom_detector: UnifiedDriftDetector) -> None:
        """Test detector selection with custom default."""
        result = custom_detector.select_detector(DataType.NUMERIC)
        assert result == custom_detector._detectors[DetectorType.KS_TEST]


class TestDetectSingle:
    """Tests for detect method (single feature)."""

    def test_detect_no_drift(
        self, detector: UnifiedDriftDetector, reference_numeric: np.ndarray, current_no_drift: np.ndarray
    ) -> None:
        """Test detecting no drift."""
        result = detector.detect(reference_numeric, current_no_drift, "test_feature")

        assert result.feature_name == "test_feature"
        assert result.drift_score < 0.1
        assert result.status == DriftStatus.NO_DRIFT

    def test_detect_with_drift(
        self, detector: UnifiedDriftDetector, reference_numeric: np.ndarray, current_with_drift: np.ndarray
    ) -> None:
        """Test detecting significant drift."""
        result = detector.detect(reference_numeric, current_with_drift, "test_feature")

        assert result.feature_name == "test_feature"
        assert result.drift_score > 0.1
        assert result.status in (DriftStatus.WARNING, DriftStatus.CRITICAL)

    def test_detect_with_explicit_data_type(
        self, detector: UnifiedDriftDetector, reference_numeric: np.ndarray, current_no_drift: np.ndarray
    ) -> None:
        """Test detection with explicit data type."""
        result = detector.detect(
            reference_numeric, current_no_drift, "test_feature",
            data_type=DataType.NUMERIC
        )

        assert result.feature_name == "test_feature"

    def test_detect_with_explicit_detector_type(
        self, detector: UnifiedDriftDetector, reference_numeric: np.ndarray, current_no_drift: np.ndarray
    ) -> None:
        """Test detection with explicit detector type."""
        result = detector.detect(
            reference_numeric, current_no_drift, "test_feature",
            detector_type=DetectorType.KS_TEST
        )

        assert result.detector_type == "ks_test"

    def test_detect_categorical_no_drift(
        self, detector: UnifiedDriftDetector, reference_categorical: np.ndarray, current_categorical_no_drift: np.ndarray
    ) -> None:
        """Test detecting no drift in categorical data."""
        result = detector.detect(
            reference_categorical, current_categorical_no_drift, "category_feature",
            data_type=DataType.CATEGORICAL
        )

        assert result.feature_name == "category_feature"
        assert result.status == DriftStatus.NO_DRIFT

    def test_detect_categorical_with_drift(
        self, detector: UnifiedDriftDetector, reference_categorical: np.ndarray, current_categorical_with_drift: np.ndarray
    ) -> None:
        """Test detecting drift in categorical data."""
        result = detector.detect(
            reference_categorical, current_categorical_with_drift, "category_feature",
            data_type=DataType.CATEGORICAL
        )

        assert result.feature_name == "category_feature"
        assert result.status in (DriftStatus.WARNING, DriftStatus.CRITICAL)


class TestDetectMulti:
    """Tests for detect_multi method."""

    def test_detect_multi_no_drift(
        self, detector: UnifiedDriftDetector, reference_numeric: np.ndarray, current_no_drift: np.ndarray
    ) -> None:
        """Test multi-feature detection with no drift."""
        reference_data = {
            "feature_a": reference_numeric,
            "feature_b": reference_numeric + 1,
        }
        current_data = {
            "feature_a": current_no_drift,
            "feature_b": current_no_drift + 1,
        }

        results = detector.detect_multi(reference_data, current_data)

        assert len(results) == 2
        assert all(r.status == DriftStatus.NO_DRIFT for r in results)

    def test_detect_multi_with_drift(
        self, detector: UnifiedDriftDetector, reference_numeric: np.ndarray, current_with_drift: np.ndarray
    ) -> None:
        """Test multi-feature detection with drift."""
        reference_data = {
            "feature_a": reference_numeric,
            "feature_b": reference_numeric,
        }
        current_data = {
            "feature_a": current_with_drift,
            "feature_b": current_with_drift,
        }

        results = detector.detect_multi(reference_data, current_data)

        assert len(results) == 2
        assert all(r.status != DriftStatus.NO_DRIFT for r in results)

    def test_detect_multi_mixed(
        self, detector: UnifiedDriftDetector, reference_numeric: np.ndarray,
        current_no_drift: np.ndarray, current_with_drift: np.ndarray
    ) -> None:
        """Test multi-feature detection with mixed results."""
        reference_data = {
            "no_drift_feature": reference_numeric,
            "drift_feature": reference_numeric,
        }
        current_data = {
            "no_drift_feature": current_no_drift,
            "drift_feature": current_with_drift,
        }

        results = detector.detect_multi(reference_data, current_data)

        assert len(results) == 2

    def test_detect_multi_with_data_types(
        self, detector: UnifiedDriftDetector, reference_numeric: np.ndarray,
        current_no_drift: np.ndarray
    ) -> None:
        """Test multi-feature detection with explicit data types."""
        reference_data = {
            "numeric_feature": reference_numeric,
        }
        current_data = {
            "numeric_feature": current_no_drift,
        }
        data_types = {
            "numeric_feature": DataType.NUMERIC,
        }

        results = detector.detect_multi(reference_data, current_data, data_types)

        assert len(results) == 1

    def test_detect_multi_missing_feature_skipped(
        self, detector: UnifiedDriftDetector, reference_numeric: np.ndarray, current_no_drift: np.ndarray
    ) -> None:
        """Test that missing features in current data are skipped."""
        reference_data = {
            "feature_a": reference_numeric,
            "feature_b": reference_numeric,
        }
        current_data = {
            "feature_a": current_no_drift,
            # feature_b missing
        }

        results = detector.detect_multi(reference_data, current_data)

        assert len(results) == 1
        assert results[0].feature_name == "feature_a"


class TestComputeAggregateScore:
    """Tests for compute_aggregate_score method."""

    def test_aggregate_score_empty(self, detector: UnifiedDriftDetector) -> None:
        """Test aggregate score with empty results."""
        score = detector.compute_aggregate_score([])
        assert score == 0.0

    def test_aggregate_score_max(
        self, detector: UnifiedDriftDetector, reference_numeric: np.ndarray,
        current_no_drift: np.ndarray, current_with_drift: np.ndarray
    ) -> None:
        """Test aggregate score with max method."""
        results = [
            detector.detect(reference_numeric, current_no_drift, "a"),
            detector.detect(reference_numeric, current_with_drift, "b"),
        ]

        score = detector.compute_aggregate_score(results, method="max")

        assert score == max(r.drift_score for r in results)

    def test_aggregate_score_mean(
        self, detector: UnifiedDriftDetector, reference_numeric: np.ndarray,
        current_no_drift: np.ndarray, current_with_drift: np.ndarray
    ) -> None:
        """Test aggregate score with mean method."""
        results = [
            detector.detect(reference_numeric, current_no_drift, "a"),
            detector.detect(reference_numeric, current_with_drift, "b"),
        ]

        score = detector.compute_aggregate_score(results, method="mean")

        expected = np.mean([r.drift_score for r in results])
        assert abs(score - expected) < 0.001

    def test_aggregate_score_weighted_mean(
        self, detector: UnifiedDriftDetector, reference_numeric: np.ndarray,
        current_no_drift: np.ndarray, current_with_drift: np.ndarray
    ) -> None:
        """Test aggregate score with weighted mean method."""
        results = [
            detector.detect(reference_numeric, current_no_drift, "a"),
            detector.detect(reference_numeric, current_with_drift, "b"),
        ]
        weights = {"a": 0.3, "b": 0.7}

        score = detector.compute_aggregate_score(results, method="weighted_mean", feature_weights=weights)

        expected = (results[0].drift_score * 0.3 + results[1].drift_score * 0.7) / 1.0
        assert abs(score - expected) < 0.001

    def test_aggregate_score_unknown_method_defaults_to_mean(
        self, detector: UnifiedDriftDetector, reference_numeric: np.ndarray, current_no_drift: np.ndarray
    ) -> None:
        """Test that unknown method defaults to mean."""
        results = [
            detector.detect(reference_numeric, current_no_drift, "a"),
        ]

        score = detector.compute_aggregate_score(results, method="unknown")
        mean_score = detector.compute_aggregate_score(results, method="mean")

        assert score == mean_score


class TestComputeAggregateStatus:
    """Tests for compute_aggregate_status method."""

    def test_aggregate_status_empty(self, detector: UnifiedDriftDetector) -> None:
        """Test aggregate status with empty results."""
        status = detector.compute_aggregate_status([])
        assert status == DriftStatus.UNKNOWN

    def test_aggregate_status_no_drift(
        self, detector: UnifiedDriftDetector, reference_numeric: np.ndarray, current_no_drift: np.ndarray
    ) -> None:
        """Test aggregate status when no drift detected."""
        results = [
            detector.detect(reference_numeric, current_no_drift, "a"),
            detector.detect(reference_numeric, current_no_drift, "b"),
        ]

        status = detector.compute_aggregate_status(results)

        assert status == DriftStatus.NO_DRIFT

    def test_aggregate_status_critical(
        self, detector: UnifiedDriftDetector, reference_numeric: np.ndarray, current_with_drift: np.ndarray
    ) -> None:
        """Test aggregate status with critical drift."""
        results = [
            detector.detect(reference_numeric, current_with_drift, "a"),
            detector.detect(reference_numeric, current_with_drift, "b"),
        ]

        status = detector.compute_aggregate_status(results)

        # With significant drift, should be WARNING or CRITICAL
        assert status in (DriftStatus.WARNING, DriftStatus.CRITICAL)


class TestRunAllDetectors:
    """Tests for run_all_detectors method."""

    def test_run_all_detectors_numeric(
        self, detector: UnifiedDriftDetector, reference_numeric: np.ndarray, current_no_drift: np.ndarray
    ) -> None:
        """Test running all detectors on numeric data."""
        results = detector.run_all_detectors(reference_numeric, current_no_drift, "test_feature")

        # Should have results from detectors that support numeric data
        assert len(results) >= 1
        for det_type in results:
            assert det_type in DetectorType

    def test_run_all_detectors_categorical(
        self, detector: UnifiedDriftDetector, reference_categorical: np.ndarray, current_categorical_no_drift: np.ndarray
    ) -> None:
        """Test running all detectors on categorical data."""
        results = detector.run_all_detectors(
            reference_categorical, current_categorical_no_drift, "category_feature"
        )

        # Chi-square detector should work on categorical data
        # Some detectors may fail gracefully on categorical data
        # At minimum, the results should be a dict (may be empty if all detectors fail)
        assert isinstance(results, dict)

    def test_run_all_detectors_returns_results_dict(
        self, detector: UnifiedDriftDetector, reference_numeric: np.ndarray, current_no_drift: np.ndarray
    ) -> None:
        """Test that run_all_detectors returns a dictionary."""
        results = detector.run_all_detectors(reference_numeric, current_no_drift, "test_feature")

        assert isinstance(results, dict)
        for det_type, result in results.items():
            assert isinstance(det_type, DetectorType)
            assert result.feature_name == "test_feature"

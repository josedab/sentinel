"""Tests for drift detector base class."""

from abc import ABC
from typing import Any

import numpy as np
import numpy.typing as npt
import pytest

from sentinel.core.models import DriftResult
from sentinel.core.types import DataType, DriftStatus
from sentinel.drift.base import DriftDetector


class ConcreteDriftDetector(DriftDetector):
    """Concrete implementation for testing abstract class."""

    name = "test_detector"
    supported_types = [DataType.NUMERIC, DataType.CATEGORICAL]

    def detect(
        self,
        reference: npt.NDArray[Any],
        current: npt.NDArray[Any],
        feature_name: str = "feature",
    ) -> DriftResult:
        """Detect drift between reference and current distributions."""
        # Simple mock implementation
        ref_mean = np.mean(reference)
        cur_mean = np.mean(current)
        diff = abs(ref_mean - cur_mean)
        drift_score = min(diff / (np.std(reference) + 1e-10), 1.0)

        return self._create_result(
            feature_name=feature_name,
            statistic=diff,
            drift_score=drift_score,
            p_value=max(0.0, 1.0 - drift_score),
        )


@pytest.fixture
def detector() -> ConcreteDriftDetector:
    """Create a concrete drift detector for testing."""
    return ConcreteDriftDetector()


@pytest.fixture
def reference_data() -> npt.NDArray[np.floating[Any]]:
    """Create reference data for testing."""
    np.random.seed(42)
    return np.random.normal(loc=0, scale=1, size=1000)


@pytest.fixture
def current_data_no_drift() -> npt.NDArray[np.floating[Any]]:
    """Create current data with no drift."""
    np.random.seed(43)
    return np.random.normal(loc=0, scale=1, size=1000)


@pytest.fixture
def current_data_with_drift() -> npt.NDArray[np.floating[Any]]:
    """Create current data with drift."""
    np.random.seed(44)
    return np.random.normal(loc=2, scale=1.5, size=1000)


class TestDriftDetectorAbstract:
    """Tests for DriftDetector abstract class structure."""

    def test_is_abstract_class(self) -> None:
        """Test that DriftDetector is an abstract base class."""
        assert issubclass(DriftDetector, ABC)

    def test_cannot_instantiate_directly(self) -> None:
        """Test that DriftDetector cannot be instantiated directly."""
        with pytest.raises(TypeError):
            DriftDetector()  # type: ignore

    def test_detect_is_abstract(self) -> None:
        """Test that detect method is abstract."""
        assert hasattr(DriftDetector.detect, "__isabstractmethod__")
        assert DriftDetector.detect.__isabstractmethod__ is True


class TestDriftDetectorInitialization:
    """Tests for detector initialization."""

    def test_default_thresholds(self) -> None:
        """Test default threshold values."""
        detector = ConcreteDriftDetector()

        assert detector.warning_threshold == 0.1
        assert detector.critical_threshold == 0.2

    def test_custom_thresholds(self) -> None:
        """Test custom threshold values."""
        detector = ConcreteDriftDetector(
            warning_threshold=0.05,
            critical_threshold=0.15,
        )

        assert detector.warning_threshold == 0.05
        assert detector.critical_threshold == 0.15

    def test_name_attribute(self, detector: ConcreteDriftDetector) -> None:
        """Test detector name attribute."""
        assert detector.name == "test_detector"

    def test_supported_types_attribute(self, detector: ConcreteDriftDetector) -> None:
        """Test supported types attribute."""
        assert DataType.NUMERIC in detector.supported_types
        assert DataType.CATEGORICAL in detector.supported_types


class TestSupportsType:
    """Tests for supports_type method."""

    def test_supports_numeric(self, detector: ConcreteDriftDetector) -> None:
        """Test that detector supports numeric type."""
        assert detector.supports_type(DataType.NUMERIC) is True

    def test_supports_categorical(self, detector: ConcreteDriftDetector) -> None:
        """Test that detector supports categorical type."""
        assert detector.supports_type(DataType.CATEGORICAL) is True

    def test_does_not_support_boolean(self, detector: ConcreteDriftDetector) -> None:
        """Test that detector does not support boolean type."""
        assert detector.supports_type(DataType.BOOLEAN) is False

    def test_does_not_support_text(self, detector: ConcreteDriftDetector) -> None:
        """Test that detector does not support text type."""
        assert detector.supports_type(DataType.TEXT) is False

    def test_does_not_support_unknown(self, detector: ConcreteDriftDetector) -> None:
        """Test that detector does not support unknown type."""
        assert detector.supports_type(DataType.UNKNOWN) is False


class TestDetermineStatus:
    """Tests for _determine_status method."""

    def test_no_drift_low_score(self, detector: ConcreteDriftDetector) -> None:
        """Test NO_DRIFT status for low scores."""
        assert detector._determine_status(0.0) == DriftStatus.NO_DRIFT
        assert detector._determine_status(0.05) == DriftStatus.NO_DRIFT
        assert detector._determine_status(0.099) == DriftStatus.NO_DRIFT

    def test_warning_medium_score(self, detector: ConcreteDriftDetector) -> None:
        """Test WARNING status for medium scores."""
        assert detector._determine_status(0.1) == DriftStatus.WARNING
        assert detector._determine_status(0.15) == DriftStatus.WARNING
        assert detector._determine_status(0.199) == DriftStatus.WARNING

    def test_critical_high_score(self, detector: ConcreteDriftDetector) -> None:
        """Test CRITICAL status for high scores."""
        assert detector._determine_status(0.2) == DriftStatus.CRITICAL
        assert detector._determine_status(0.5) == DriftStatus.CRITICAL
        assert detector._determine_status(1.0) == DriftStatus.CRITICAL

    def test_custom_thresholds(self) -> None:
        """Test status determination with custom thresholds."""
        detector = ConcreteDriftDetector(
            warning_threshold=0.05,
            critical_threshold=0.1,
        )

        assert detector._determine_status(0.03) == DriftStatus.NO_DRIFT
        assert detector._determine_status(0.07) == DriftStatus.WARNING
        assert detector._determine_status(0.15) == DriftStatus.CRITICAL


class TestCleanArray:
    """Tests for _clean_array method."""

    def test_clean_removes_nan(self, detector: ConcreteDriftDetector) -> None:
        """Test that NaN values are removed."""
        arr = np.array([1.0, np.nan, 2.0, np.nan, 3.0])
        cleaned = detector._clean_array(arr)

        assert len(cleaned) == 3
        assert not np.any(np.isnan(cleaned))

    def test_clean_removes_inf(self, detector: ConcreteDriftDetector) -> None:
        """Test that Inf values are removed."""
        arr = np.array([1.0, np.inf, 2.0, -np.inf, 3.0])
        cleaned = detector._clean_array(arr)

        assert len(cleaned) == 3
        assert not np.any(np.isinf(cleaned))

    def test_clean_preserves_valid(self, detector: ConcreteDriftDetector) -> None:
        """Test that valid values are preserved."""
        arr = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        cleaned = detector._clean_array(arr)

        np.testing.assert_array_equal(cleaned, arr)

    def test_clean_converts_to_float(self, detector: ConcreteDriftDetector) -> None:
        """Test that array is converted to float."""
        arr = np.array([1, 2, 3, 4, 5], dtype=np.int32)
        cleaned = detector._clean_array(arr)

        assert cleaned.dtype == np.float64

    def test_clean_non_numeric(self, detector: ConcreteDriftDetector) -> None:
        """Test cleaning non-numeric array."""
        arr = np.array(["a", "b", "c"])
        cleaned = detector._clean_array(arr, numeric=False)

        np.testing.assert_array_equal(cleaned, arr)


class TestValidateInputs:
    """Tests for _validate_inputs method."""

    def test_valid_inputs(
        self,
        detector: ConcreteDriftDetector,
        reference_data: npt.NDArray[np.floating[Any]],
        current_data_no_drift: npt.NDArray[np.floating[Any]],
    ) -> None:
        """Test validation passes for valid inputs."""
        ref_clean, cur_clean = detector._validate_inputs(
            reference_data, current_data_no_drift
        )

        assert len(ref_clean) >= 10
        assert len(cur_clean) >= 10

    def test_insufficient_reference_samples(
        self, detector: ConcreteDriftDetector
    ) -> None:
        """Test validation fails for insufficient reference samples."""
        reference = np.array([1.0, 2.0, 3.0])  # Only 3 samples
        current = np.array([1.0] * 100)

        with pytest.raises(ValueError, match="Reference has insufficient samples"):
            detector._validate_inputs(reference, current, min_samples=10)

    def test_insufficient_current_samples(
        self, detector: ConcreteDriftDetector
    ) -> None:
        """Test validation fails for insufficient current samples."""
        reference = np.array([1.0] * 100)
        current = np.array([1.0, 2.0, 3.0])  # Only 3 samples

        with pytest.raises(ValueError, match="Current has insufficient samples"):
            detector._validate_inputs(reference, current, min_samples=10)

    def test_custom_min_samples(self, detector: ConcreteDriftDetector) -> None:
        """Test validation with custom minimum samples."""
        reference = np.array([1.0] * 5)
        current = np.array([1.0] * 5)

        # Should pass with min_samples=5
        ref_clean, cur_clean = detector._validate_inputs(
            reference, current, min_samples=5
        )
        assert len(ref_clean) == 5

        # Should fail with min_samples=10
        with pytest.raises(ValueError):
            detector._validate_inputs(reference, current, min_samples=10)

    def test_cleans_invalid_values(self, detector: ConcreteDriftDetector) -> None:
        """Test that validation cleans invalid values."""
        reference = np.array([1.0, np.nan, 2.0] * 50)  # 150 values, 100 valid
        current = np.array([1.0, np.inf, 2.0] * 50)

        ref_clean, cur_clean = detector._validate_inputs(reference, current)

        assert not np.any(np.isnan(ref_clean))
        assert not np.any(np.isinf(cur_clean))


class TestCreateResult:
    """Tests for _create_result method."""

    def test_creates_drift_result(self, detector: ConcreteDriftDetector) -> None:
        """Test that _create_result creates a DriftResult."""
        result = detector._create_result(
            feature_name="test_feature",
            statistic=0.5,
            drift_score=0.15,
        )

        assert isinstance(result, DriftResult)
        assert result.feature_name == "test_feature"
        assert result.statistic == 0.5
        assert result.drift_score == 0.15

    def test_includes_detector_type(self, detector: ConcreteDriftDetector) -> None:
        """Test that result includes detector type."""
        result = detector._create_result(
            feature_name="test",
            statistic=0.1,
            drift_score=0.1,
        )

        assert result.detector_type == "test_detector"

    def test_includes_thresholds(self, detector: ConcreteDriftDetector) -> None:
        """Test that result includes threshold values."""
        result = detector._create_result(
            feature_name="test",
            statistic=0.1,
            drift_score=0.1,
        )

        assert result.threshold_warning == detector.warning_threshold
        assert result.threshold_critical == detector.critical_threshold

    def test_includes_p_value(self, detector: ConcreteDriftDetector) -> None:
        """Test that result includes p-value when provided."""
        result = detector._create_result(
            feature_name="test",
            statistic=0.1,
            drift_score=0.1,
            p_value=0.05,
        )

        assert result.p_value == 0.05

    def test_includes_metadata(self, detector: ConcreteDriftDetector) -> None:
        """Test that result includes metadata when provided."""
        metadata = {"method": "test", "samples": 100}
        result = detector._create_result(
            feature_name="test",
            statistic=0.1,
            drift_score=0.1,
            metadata=metadata,
        )

        assert result.metadata == metadata

    def test_determines_correct_status(self, detector: ConcreteDriftDetector) -> None:
        """Test that result has correct status based on score."""
        # No drift
        result = detector._create_result(
            feature_name="test",
            statistic=0.05,
            drift_score=0.05,
        )
        assert result.status == DriftStatus.NO_DRIFT

        # Warning
        result = detector._create_result(
            feature_name="test",
            statistic=0.15,
            drift_score=0.15,
        )
        assert result.status == DriftStatus.WARNING

        # Critical
        result = detector._create_result(
            feature_name="test",
            statistic=0.25,
            drift_score=0.25,
        )
        assert result.status == DriftStatus.CRITICAL


class TestDetectMethod:
    """Tests for detect method implementation."""

    def test_detect_no_drift(
        self,
        detector: ConcreteDriftDetector,
        reference_data: npt.NDArray[np.floating[Any]],
        current_data_no_drift: npt.NDArray[np.floating[Any]],
    ) -> None:
        """Test detection with no drift."""
        result = detector.detect(reference_data, current_data_no_drift, "test_feature")

        assert isinstance(result, DriftResult)
        assert result.feature_name == "test_feature"
        assert result.drift_score < 0.2  # Should be low

    def test_detect_with_drift(
        self,
        detector: ConcreteDriftDetector,
        reference_data: npt.NDArray[np.floating[Any]],
        current_data_with_drift: npt.NDArray[np.floating[Any]],
    ) -> None:
        """Test detection with drift."""
        result = detector.detect(reference_data, current_data_with_drift, "test_feature")

        assert isinstance(result, DriftResult)
        assert result.drift_score > 0.1  # Should detect some drift

    def test_detect_default_feature_name(
        self,
        detector: ConcreteDriftDetector,
        reference_data: npt.NDArray[np.floating[Any]],
        current_data_no_drift: npt.NDArray[np.floating[Any]],
    ) -> None:
        """Test detection with default feature name."""
        result = detector.detect(reference_data, current_data_no_drift)

        assert result.feature_name == "feature"

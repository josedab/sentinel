"""Property-based tests for drift detectors using Hypothesis."""

import numpy as np
import pytest
from hypothesis import given, settings, assume
from hypothesis import strategies as st
from hypothesis.extra.numpy import arrays

from sentinel.core.types import DriftStatus
from sentinel.drift.ks_test import KSTestDetector
from sentinel.drift.psi import PSIDetector
from sentinel.drift.js_divergence import JSDivergenceDetector


# Custom strategies for generating test data
numeric_array = arrays(
    dtype=np.float64,
    shape=st.integers(min_value=50, max_value=500),
    elements=st.floats(min_value=-1000, max_value=1000, allow_nan=False, allow_infinity=False),
)

small_numeric_array = arrays(
    dtype=np.float64,
    shape=st.integers(min_value=20, max_value=100),
    elements=st.floats(min_value=-100, max_value=100, allow_nan=False, allow_infinity=False),
)


class TestKSTestDetectorProperties:
    """Property-based tests for KS Test detector."""

    @given(data=numeric_array)
    @settings(max_examples=50, deadline=None)
    def test_identical_distributions_low_drift(self, data: np.ndarray) -> None:
        """KS test should report low/no drift for identical distributions."""
        assume(len(data) >= 20)
        assume(np.std(data) > 0.001)  # Need some variance

        detector = KSTestDetector()
        result = detector.detect(
            reference=data,
            current=data.copy(),
            feature_name="test_feature",
        )

        # Identical distributions should have very low drift
        assert result.drift_score < 0.1
        assert result.statistic < 0.1
        assert result.status == DriftStatus.NO_DRIFT

    @given(
        reference=numeric_array,
        shift=st.floats(min_value=2.0, max_value=10.0),
    )
    @settings(max_examples=30, deadline=None)
    def test_shifted_distribution_detects_drift(
        self,
        reference: np.ndarray,
        shift: float,
    ) -> None:
        """KS test should detect drift when distribution is significantly shifted."""
        assume(len(reference) >= 50)
        assume(np.std(reference) > 0.01)

        # Shift by multiple standard deviations
        std = np.std(reference)
        current = reference + (shift * std)

        detector = KSTestDetector(warning_threshold=0.1, critical_threshold=0.2)
        result = detector.detect(
            reference=reference,
            current=current,
            feature_name="test_feature",
        )

        # Significant shift should be detected
        assert result.drift_score > 0.1  # At least warning level
        assert result.status in (DriftStatus.WARNING, DriftStatus.CRITICAL)

    @given(data=numeric_array)
    @settings(max_examples=50, deadline=None)
    def test_drift_score_bounded(self, data: np.ndarray) -> None:
        """Drift score should always be between 0 and 1."""
        assume(len(data) >= 20)

        detector = KSTestDetector()

        # Test with same data
        result = detector.detect(
            reference=data,
            current=data,
            feature_name="test_feature",
        )
        assert 0.0 <= result.drift_score <= 1.0

        # Test with shuffled data
        shuffled = np.random.permutation(data)
        result = detector.detect(
            reference=data,
            current=shuffled,
            feature_name="test_feature",
        )
        assert 0.0 <= result.drift_score <= 1.0

    @given(data=numeric_array)
    @settings(max_examples=30, deadline=None)
    def test_p_value_valid(self, data: np.ndarray) -> None:
        """P-value should always be between 0 and 1."""
        assume(len(data) >= 20)

        detector = KSTestDetector()
        result = detector.detect(
            reference=data,
            current=np.random.permutation(data),
            feature_name="test_feature",
        )

        assert result.p_value is not None
        assert 0.0 <= result.p_value <= 1.0


class TestPSIDetectorProperties:
    """Property-based tests for PSI detector."""

    @given(data=numeric_array)
    @settings(max_examples=50, deadline=None)
    def test_identical_distributions_zero_psi(self, data: np.ndarray) -> None:
        """PSI should be approximately 0 for identical distributions."""
        assume(len(data) >= 50)
        assume(np.std(data) > 0.01)

        detector = PSIDetector(n_bins=10)
        result = detector.detect(
            reference=data,
            current=data.copy(),
            feature_name="test_feature",
        )

        # PSI for identical distributions should be very close to 0
        assert result.statistic < 0.01
        assert result.status == DriftStatus.NO_DRIFT

    @given(
        reference=numeric_array,
        scale_factor=st.floats(min_value=2.0, max_value=5.0),
    )
    @settings(max_examples=30, deadline=None)
    def test_scaled_distribution_detects_drift(
        self,
        reference: np.ndarray,
        scale_factor: float,
    ) -> None:
        """PSI should detect drift when distribution is significantly scaled."""
        assume(len(reference) >= 100)
        assume(np.std(reference) > 0.1)

        # Scale the distribution
        mean = np.mean(reference)
        current = (reference - mean) * scale_factor + mean

        detector = PSIDetector(n_bins=10, warning_threshold=0.1, critical_threshold=0.2)
        result = detector.detect(
            reference=reference,
            current=current,
            feature_name="test_feature",
        )

        # Significant scaling should be detected
        assert result.statistic > 0.05  # PSI should be noticeable

    @given(data=numeric_array, n_bins=st.integers(min_value=5, max_value=20))
    @settings(max_examples=30, deadline=None)
    def test_psi_non_negative(self, data: np.ndarray, n_bins: int) -> None:
        """PSI should always be non-negative."""
        assume(len(data) >= n_bins * 5)  # Need enough data for bins
        assume(np.std(data) > 0.01)

        detector = PSIDetector(n_bins=n_bins)

        # Generate different current data
        current = data + np.random.normal(0, np.std(data) * 0.5, size=len(data))

        result = detector.detect(
            reference=data,
            current=current,
            feature_name="test_feature",
        )

        assert result.statistic >= 0.0
        assert result.drift_score >= 0.0

    @given(
        reference=small_numeric_array,
        current=small_numeric_array,
    )
    @settings(max_examples=30, deadline=None)
    def test_psi_symmetric_approximately(
        self,
        reference: np.ndarray,
        current: np.ndarray,
    ) -> None:
        """PSI should be approximately symmetric."""
        assume(len(reference) >= 30)
        assume(len(current) >= 30)
        assume(np.std(reference) > 0.01)
        assume(np.std(current) > 0.01)

        detector = PSIDetector(n_bins=5)

        result1 = detector.detect(
            reference=reference,
            current=current,
            feature_name="test_feature",
        )
        result2 = detector.detect(
            reference=current,
            current=reference,
            feature_name="test_feature",
        )

        # PSI should be similar in both directions (not exactly equal due to binning)
        assert abs(result1.statistic - result2.statistic) < 0.5


class TestJSDivergenceDetectorProperties:
    """Property-based tests for JS Divergence detector."""

    @given(data=numeric_array)
    @settings(max_examples=50, deadline=None)
    def test_identical_distributions_zero_divergence(self, data: np.ndarray) -> None:
        """JS divergence should be 0 for identical distributions."""
        assume(len(data) >= 50)
        assume(np.std(data) > 0.01)

        detector = JSDivergenceDetector(n_bins=10)
        result = detector.detect(
            reference=data,
            current=data.copy(),
            feature_name="test_feature",
        )

        # JS divergence for identical distributions should be 0
        assert result.statistic < 0.01
        assert result.status == DriftStatus.NO_DRIFT

    @given(data=numeric_array)
    @settings(max_examples=50, deadline=None)
    def test_js_divergence_bounded(self, data: np.ndarray) -> None:
        """JS divergence should always be between 0 and 1."""
        assume(len(data) >= 50)
        assume(np.std(data) > 0.01)

        detector = JSDivergenceDetector(n_bins=10)

        # Generate very different distribution
        current = np.random.uniform(-1000, 1000, size=len(data))

        result = detector.detect(
            reference=data,
            current=current,
            feature_name="test_feature",
        )

        assert 0.0 <= result.statistic <= 1.0
        assert 0.0 <= result.drift_score <= 1.0

    @given(
        reference=small_numeric_array,
        current=small_numeric_array,
    )
    @settings(max_examples=30, deadline=None)
    def test_js_divergence_symmetric(
        self,
        reference: np.ndarray,
        current: np.ndarray,
    ) -> None:
        """JS divergence should be symmetric: D(P||Q) = D(Q||P)."""
        assume(len(reference) >= 30)
        assume(len(current) >= 30)
        assume(np.std(reference) > 0.01)
        assume(np.std(current) > 0.01)

        detector = JSDivergenceDetector(n_bins=5)

        result1 = detector.detect(
            reference=reference,
            current=current,
            feature_name="test_feature",
        )
        result2 = detector.detect(
            reference=current,
            current=reference,
            feature_name="test_feature",
        )

        # JS divergence should be exactly symmetric
        assert abs(result1.statistic - result2.statistic) < 0.01


class TestDriftStatusProperties:
    """Property-based tests for drift status determination."""

    @given(
        score=st.floats(min_value=0.0, max_value=1.0),
        warning=st.floats(min_value=0.05, max_value=0.3),
        critical=st.floats(min_value=0.1, max_value=0.5),
    )
    @settings(max_examples=100)
    def test_drift_status_thresholds(
        self,
        score: float,
        warning: float,
        critical: float,
    ) -> None:
        """Drift status should respect threshold ordering."""
        assume(warning < critical)

        status = DriftStatus.from_score(score, warning, critical)

        if score < warning:
            assert status == DriftStatus.NO_DRIFT
        elif score < critical:
            assert status == DriftStatus.WARNING
        else:
            assert status == DriftStatus.CRITICAL

    @given(
        score=st.floats(min_value=0.0, max_value=1.0),
    )
    @settings(max_examples=50)
    def test_drift_status_is_drifted_property(self, score: float) -> None:
        """is_drifted should be True only for WARNING and CRITICAL."""
        status = DriftStatus.from_score(score, 0.1, 0.2)

        if status in (DriftStatus.WARNING, DriftStatus.CRITICAL):
            assert status.is_drifted
        else:
            assert not status.is_drifted

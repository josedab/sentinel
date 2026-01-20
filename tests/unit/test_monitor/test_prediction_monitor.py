"""Tests for prediction distribution monitoring."""

from typing import Any

import numpy as np
import numpy.typing as npt
import pytest

from sentinel.core.models import DriftResult
from sentinel.core.types import DriftStatus
from sentinel.exceptions import InsufficientDataError, ReferenceDataNotFoundError
from sentinel.monitor.prediction_monitor import PredictionMonitor


@pytest.fixture
def classification_monitor() -> PredictionMonitor:
    """Create a classification prediction monitor."""
    return PredictionMonitor(
        model_id="model-123",
        prediction_type="classification",
        warning_threshold=0.1,
        critical_threshold=0.2,
        min_samples=50,
        n_classes=3,
    )


@pytest.fixture
def regression_monitor() -> PredictionMonitor:
    """Create a regression prediction monitor."""
    return PredictionMonitor(
        model_id="model-456",
        prediction_type="regression",
        warning_threshold=0.1,
        critical_threshold=0.2,
        min_samples=50,
    )


@pytest.fixture
def reference_predictions_classification() -> npt.NDArray[Any]:
    """Create reference predictions for classification."""
    np.random.seed(42)
    return np.random.choice([0, 1, 2], size=200, p=[0.5, 0.3, 0.2])


@pytest.fixture
def reference_predictions_regression() -> npt.NDArray[np.floating[Any]]:
    """Create reference predictions for regression."""
    np.random.seed(42)
    return np.random.normal(loc=50, scale=10, size=200)


@pytest.fixture
def reference_probabilities() -> npt.NDArray[np.floating[Any]]:
    """Create reference probabilities for classification."""
    np.random.seed(42)
    probas = np.random.dirichlet([5, 3, 2], size=200)
    return probas


@pytest.fixture
def reference_binary_probabilities() -> npt.NDArray[np.floating[Any]]:
    """Create reference probabilities for binary classification."""
    np.random.seed(42)
    return np.random.beta(5, 2, size=200)


class TestPredictionMonitorInitialization:
    """Tests for PredictionMonitor initialization."""

    def test_default_initialization(self) -> None:
        """Test default initialization values."""
        monitor = PredictionMonitor(model_id="test-model")

        assert monitor.model_id == "test-model"
        assert monitor.prediction_type == "classification"
        assert monitor.warning_threshold == 0.1
        assert monitor.critical_threshold == 0.2
        assert monitor.min_samples == 100
        assert monitor.n_classes is None

    def test_custom_initialization(self) -> None:
        """Test custom initialization values."""
        monitor = PredictionMonitor(
            model_id="custom-model",
            prediction_type="regression",
            warning_threshold=0.05,
            critical_threshold=0.15,
            min_samples=50,
            n_classes=5,
        )

        assert monitor.model_id == "custom-model"
        assert monitor.prediction_type == "regression"
        assert monitor.warning_threshold == 0.05
        assert monitor.critical_threshold == 0.15
        assert monitor.min_samples == 50
        assert monitor.n_classes == 5

    def test_detector_created(self, classification_monitor: PredictionMonitor) -> None:
        """Test that internal detector is created."""
        assert classification_monitor._detector is not None


class TestSetReferencePredictions:
    """Tests for set_reference_predictions method."""

    def test_set_classification_predictions(
        self,
        classification_monitor: PredictionMonitor,
        reference_predictions_classification: npt.NDArray[Any],
    ) -> None:
        """Test setting classification reference predictions."""
        stats = classification_monitor.set_reference_predictions(
            reference_predictions_classification
        )

        assert "classes" in stats
        assert "counts" in stats
        assert "proportions" in stats
        assert "n" in stats
        assert stats["n"] == len(reference_predictions_classification)

    def test_set_regression_predictions(
        self,
        regression_monitor: PredictionMonitor,
        reference_predictions_regression: npt.NDArray[np.floating[Any]],
    ) -> None:
        """Test setting regression reference predictions."""
        stats = regression_monitor.set_reference_predictions(
            reference_predictions_regression
        )

        assert "mean" in stats
        assert "std" in stats
        assert "min" in stats
        assert "max" in stats

    def test_insufficient_samples_raises_error(
        self, classification_monitor: PredictionMonitor
    ) -> None:
        """Test that insufficient samples raises error."""
        small_data = np.array([0, 1, 2, 0, 1])  # Only 5 samples

        with pytest.raises(InsufficientDataError):
            classification_monitor.set_reference_predictions(small_data)

    def test_updates_n_classes(
        self,
        reference_predictions_classification: npt.NDArray[Any],
    ) -> None:
        """Test that n_classes is updated from data."""
        monitor = PredictionMonitor(model_id="test", min_samples=50)
        monitor.set_reference_predictions(reference_predictions_classification)

        assert monitor.n_classes == 3  # Classes 0, 1, 2

    def test_stores_reference_predictions(
        self,
        classification_monitor: PredictionMonitor,
        reference_predictions_classification: npt.NDArray[Any],
    ) -> None:
        """Test that reference predictions are stored."""
        classification_monitor.set_reference_predictions(
            reference_predictions_classification
        )

        assert classification_monitor._reference_predictions is not None
        assert len(classification_monitor._reference_predictions) == len(
            reference_predictions_classification
        )


class TestSetReferenceProbabilities:
    """Tests for set_reference_probabilities method."""

    def test_set_multiclass_probabilities(
        self,
        classification_monitor: PredictionMonitor,
        reference_probabilities: npt.NDArray[np.floating[Any]],
    ) -> None:
        """Test setting multiclass probabilities."""
        stats = classification_monitor.set_reference_probabilities(
            reference_probabilities
        )

        assert "n_classes" in stats
        assert stats["n_classes"] == 3
        assert "n_samples" in stats
        assert "class_0" in stats
        assert "class_1" in stats
        assert "class_2" in stats

    def test_set_binary_probabilities(
        self,
        classification_monitor: PredictionMonitor,
        reference_binary_probabilities: npt.NDArray[np.floating[Any]],
    ) -> None:
        """Test setting binary classification probabilities."""
        stats = classification_monitor.set_reference_probabilities(
            reference_binary_probabilities
        )

        assert "mean" in stats
        assert "std" in stats
        assert "n_samples" in stats

    def test_insufficient_samples_raises_error(
        self, classification_monitor: PredictionMonitor
    ) -> None:
        """Test that insufficient samples raises error."""
        small_probas = np.array([[0.8, 0.2], [0.6, 0.4]])  # Only 2 samples

        with pytest.raises(InsufficientDataError):
            classification_monitor.set_reference_probabilities(small_probas)

    def test_stores_reference_probas(
        self,
        classification_monitor: PredictionMonitor,
        reference_probabilities: npt.NDArray[np.floating[Any]],
    ) -> None:
        """Test that reference probabilities are stored."""
        classification_monitor.set_reference_probabilities(reference_probabilities)

        assert classification_monitor._reference_probas is not None


class TestCheckPredictionDrift:
    """Tests for check_prediction_drift method."""

    def test_no_reference_raises_error(
        self, classification_monitor: PredictionMonitor
    ) -> None:
        """Test that missing reference raises error."""
        current = np.array([0, 1, 2] * 50)

        with pytest.raises(ReferenceDataNotFoundError):
            classification_monitor.check_prediction_drift(current)

    def test_insufficient_current_samples_raises_error(
        self,
        classification_monitor: PredictionMonitor,
        reference_predictions_classification: npt.NDArray[Any],
    ) -> None:
        """Test that insufficient current samples raises error."""
        classification_monitor.set_reference_predictions(
            reference_predictions_classification
        )
        small_current = np.array([0, 1, 2])

        with pytest.raises(InsufficientDataError):
            classification_monitor.check_prediction_drift(small_current)

    def test_returns_drift_result(
        self,
        classification_monitor: PredictionMonitor,
        reference_predictions_classification: npt.NDArray[Any],
    ) -> None:
        """Test that check returns a DriftResult."""
        classification_monitor.set_reference_predictions(
            reference_predictions_classification
        )
        np.random.seed(43)
        current = np.random.choice([0, 1, 2], size=100, p=[0.5, 0.3, 0.2])

        result = classification_monitor.check_prediction_drift(current)

        assert isinstance(result, DriftResult)
        assert result.feature_name == "prediction"

    def test_detects_no_drift(
        self,
        classification_monitor: PredictionMonitor,
        reference_predictions_classification: npt.NDArray[Any],
    ) -> None:
        """Test detection of no drift with similar distributions."""
        classification_monitor.set_reference_predictions(
            reference_predictions_classification
        )
        np.random.seed(43)
        current = np.random.choice([0, 1, 2], size=100, p=[0.5, 0.3, 0.2])

        result = classification_monitor.check_prediction_drift(current)

        assert result.drift_score < 0.2

    def test_detects_drift(
        self,
        classification_monitor: PredictionMonitor,
        reference_predictions_classification: npt.NDArray[Any],
    ) -> None:
        """Test detection of drift with different distributions."""
        classification_monitor.set_reference_predictions(
            reference_predictions_classification
        )
        # Create shifted distribution
        current = np.random.choice([0, 1, 2], size=100, p=[0.1, 0.2, 0.7])

        result = classification_monitor.check_prediction_drift(current)

        assert result.drift_score > 0.0

    def test_regression_prediction_drift(
        self,
        regression_monitor: PredictionMonitor,
        reference_predictions_regression: npt.NDArray[np.floating[Any]],
    ) -> None:
        """Test regression prediction drift detection."""
        regression_monitor.set_reference_predictions(reference_predictions_regression)
        np.random.seed(43)
        current = np.random.normal(loc=50, scale=10, size=100)

        result = regression_monitor.check_prediction_drift(current)

        assert isinstance(result, DriftResult)


class TestCheckProbabilityDrift:
    """Tests for check_probability_drift method."""

    def test_no_reference_raises_error(
        self, classification_monitor: PredictionMonitor
    ) -> None:
        """Test that missing reference raises error."""
        current = np.random.dirichlet([5, 3, 2], size=100)

        with pytest.raises(ReferenceDataNotFoundError):
            classification_monitor.check_probability_drift(current)

    def test_insufficient_current_samples_raises_error(
        self,
        classification_monitor: PredictionMonitor,
        reference_probabilities: npt.NDArray[np.floating[Any]],
    ) -> None:
        """Test that insufficient current samples raises error."""
        classification_monitor.set_reference_probabilities(reference_probabilities)
        small_current = np.random.dirichlet([5, 3, 2], size=5)

        with pytest.raises(InsufficientDataError):
            classification_monitor.check_probability_drift(small_current)

    def test_returns_list_of_results(
        self,
        classification_monitor: PredictionMonitor,
        reference_probabilities: npt.NDArray[np.floating[Any]],
    ) -> None:
        """Test that check returns a list of DriftResults."""
        classification_monitor.set_reference_probabilities(reference_probabilities)
        np.random.seed(43)
        current = np.random.dirichlet([5, 3, 2], size=100)

        results = classification_monitor.check_probability_drift(current)

        assert isinstance(results, list)
        assert len(results) == 3  # One per class
        assert all(isinstance(r, DriftResult) for r in results)

    def test_result_feature_names(
        self,
        classification_monitor: PredictionMonitor,
        reference_probabilities: npt.NDArray[np.floating[Any]],
    ) -> None:
        """Test that results have proper feature names."""
        classification_monitor.set_reference_probabilities(reference_probabilities)
        np.random.seed(43)
        current = np.random.dirichlet([5, 3, 2], size=100)

        results = classification_monitor.check_probability_drift(current)

        assert results[0].feature_name == "proba_class_0"
        assert results[1].feature_name == "proba_class_1"
        assert results[2].feature_name == "proba_class_2"

    def test_binary_probability_drift(
        self,
        classification_monitor: PredictionMonitor,
        reference_binary_probabilities: npt.NDArray[np.floating[Any]],
    ) -> None:
        """Test binary probability drift detection."""
        classification_monitor.set_reference_probabilities(
            reference_binary_probabilities
        )
        np.random.seed(43)
        current = np.random.beta(5, 2, size=100)

        results = classification_monitor.check_probability_drift(current)

        assert len(results) == 1
        assert results[0].feature_name == "proba"


class TestCheckAllDrift:
    """Tests for check_all_drift method."""

    def test_returns_empty_without_reference(
        self, classification_monitor: PredictionMonitor
    ) -> None:
        """Test that empty list is returned without reference."""
        current_preds = np.array([0, 1, 2] * 50)
        results = classification_monitor.check_all_drift(
            current_predictions=current_preds
        )

        assert results == []

    def test_includes_prediction_results(
        self,
        classification_monitor: PredictionMonitor,
        reference_predictions_classification: npt.NDArray[Any],
    ) -> None:
        """Test that prediction drift is included."""
        classification_monitor.set_reference_predictions(
            reference_predictions_classification
        )
        np.random.seed(43)
        current = np.random.choice([0, 1, 2], size=100, p=[0.5, 0.3, 0.2])

        results = classification_monitor.check_all_drift(current_predictions=current)

        assert len(results) >= 1
        assert any(r.feature_name == "prediction" for r in results)

    def test_includes_probability_results(
        self,
        classification_monitor: PredictionMonitor,
        reference_probabilities: npt.NDArray[np.floating[Any]],
    ) -> None:
        """Test that probability drift is included."""
        classification_monitor.set_reference_probabilities(reference_probabilities)
        np.random.seed(43)
        current = np.random.dirichlet([5, 3, 2], size=100)

        results = classification_monitor.check_all_drift(current_probas=current)

        assert len(results) == 3
        assert any("proba_class" in r.feature_name for r in results)

    def test_includes_both_when_available(
        self,
        classification_monitor: PredictionMonitor,
        reference_predictions_classification: npt.NDArray[Any],
        reference_probabilities: npt.NDArray[np.floating[Any]],
    ) -> None:
        """Test that both prediction and probability drift are included."""
        classification_monitor.set_reference_predictions(
            reference_predictions_classification
        )
        classification_monitor.set_reference_probabilities(reference_probabilities)

        np.random.seed(43)
        current_preds = np.random.choice([0, 1, 2], size=100, p=[0.5, 0.3, 0.2])
        current_probas = np.random.dirichlet([5, 3, 2], size=100)

        results = classification_monitor.check_all_drift(
            current_predictions=current_preds,
            current_probas=current_probas,
        )

        assert len(results) == 4  # 1 prediction + 3 probabilities

    def test_handles_insufficient_data_gracefully(
        self,
        classification_monitor: PredictionMonitor,
        reference_predictions_classification: npt.NDArray[Any],
    ) -> None:
        """Test that insufficient data is handled gracefully."""
        classification_monitor.set_reference_predictions(
            reference_predictions_classification
        )
        small_current = np.array([0, 1, 2])  # Too few samples

        results = classification_monitor.check_all_drift(
            current_predictions=small_current
        )

        assert results == []  # Should return empty, not raise


class TestGetReferenceStats:
    """Tests for get_reference_stats method."""

    def test_returns_empty_initially(
        self, classification_monitor: PredictionMonitor
    ) -> None:
        """Test that empty dict is returned initially."""
        stats = classification_monitor.get_reference_stats()
        assert stats == {}

    def test_returns_prediction_stats(
        self,
        classification_monitor: PredictionMonitor,
        reference_predictions_classification: npt.NDArray[Any],
    ) -> None:
        """Test that prediction stats are returned."""
        classification_monitor.set_reference_predictions(
            reference_predictions_classification
        )
        stats = classification_monitor.get_reference_stats()

        assert "predictions" in stats

    def test_returns_probability_stats(
        self,
        classification_monitor: PredictionMonitor,
        reference_probabilities: npt.NDArray[np.floating[Any]],
    ) -> None:
        """Test that probability stats are returned."""
        classification_monitor.set_reference_probabilities(reference_probabilities)
        stats = classification_monitor.get_reference_stats()

        assert "probabilities" in stats

    def test_returns_copy(
        self,
        classification_monitor: PredictionMonitor,
        reference_predictions_classification: npt.NDArray[Any],
    ) -> None:
        """Test that a copy is returned, not the original."""
        classification_monitor.set_reference_predictions(
            reference_predictions_classification
        )
        stats = classification_monitor.get_reference_stats()
        stats["modified"] = True

        original_stats = classification_monitor.get_reference_stats()
        assert "modified" not in original_stats


class TestGetOverallStatus:
    """Tests for get_overall_status method."""

    def test_returns_unknown_for_empty(
        self, classification_monitor: PredictionMonitor
    ) -> None:
        """Test that UNKNOWN is returned for empty results."""
        status = classification_monitor.get_overall_status([])
        assert status == DriftStatus.UNKNOWN

    def test_returns_most_severe_status(
        self,
        classification_monitor: PredictionMonitor,
    ) -> None:
        """Test that most severe status is returned."""
        results = [
            DriftResult(
                feature_name="f1",
                detector_type="test",
                statistic=0.05,
                drift_score=0.05,
                status=DriftStatus.NO_DRIFT,
                threshold_warning=0.1,
                threshold_critical=0.2,
            ),
            DriftResult(
                feature_name="f2",
                detector_type="test",
                statistic=0.15,
                drift_score=0.15,
                status=DriftStatus.WARNING,
                threshold_warning=0.1,
                threshold_critical=0.2,
            ),
            DriftResult(
                feature_name="f3",
                detector_type="test",
                statistic=0.25,
                drift_score=0.25,
                status=DriftStatus.CRITICAL,
                threshold_warning=0.1,
                threshold_critical=0.2,
            ),
        ]

        status = classification_monitor.get_overall_status(results)
        assert status == DriftStatus.CRITICAL


class TestGetOverallScore:
    """Tests for get_overall_score method."""

    def test_returns_zero_for_empty(
        self, classification_monitor: PredictionMonitor
    ) -> None:
        """Test that 0.0 is returned for empty results."""
        score = classification_monitor.get_overall_score([])
        assert score == 0.0

    def test_returns_max_score(
        self, classification_monitor: PredictionMonitor
    ) -> None:
        """Test that max score is returned."""
        results = [
            DriftResult(
                feature_name="f1",
                detector_type="test",
                statistic=0.05,
                drift_score=0.05,
                status=DriftStatus.NO_DRIFT,
                threshold_warning=0.1,
                threshold_critical=0.2,
            ),
            DriftResult(
                feature_name="f2",
                detector_type="test",
                statistic=0.15,
                drift_score=0.15,
                status=DriftStatus.WARNING,
                threshold_warning=0.1,
                threshold_critical=0.2,
            ),
        ]

        score = classification_monitor.get_overall_score(results)
        assert score == 0.15

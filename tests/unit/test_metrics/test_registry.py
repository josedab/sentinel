"""Tests for the Prometheus metrics registry."""

import pytest
from prometheus_client import CollectorRegistry

from sentinel.metrics.registry import (
    ALERTS_TOTAL,
    API_REQUEST_DURATION,
    API_REQUESTS_TOTAL,
    DRIFT_SCORE,
    DRIFT_STATUS,
    MODELS_TOTAL,
    PREDICTIONS_TOTAL,
    get_metrics_registry,
)


class TestMetricsRegistry:
    """Tests for metrics registry initialization."""

    def test_get_metrics_registry_returns_collector_registry(self) -> None:
        """Registry getter returns CollectorRegistry instance."""
        registry = get_metrics_registry()
        assert isinstance(registry, CollectorRegistry)

    def test_get_metrics_registry_returns_same_instance(self) -> None:
        """Registry getter returns same instance on multiple calls."""
        registry1 = get_metrics_registry()
        registry2 = get_metrics_registry()
        assert registry1 is registry2


class TestBusinessMetrics:
    """Tests for business metric definitions."""

    def test_predictions_total_labels(self) -> None:
        """Predictions counter has correct labels."""
        assert PREDICTIONS_TOTAL._labelnames == ("model_id", "model_name")

    def test_predictions_total_increment(self) -> None:
        """Predictions counter can be incremented."""
        initial = PREDICTIONS_TOTAL.labels(
            model_id="test-model",
            model_name="Test Model",
        )._value.get()

        PREDICTIONS_TOTAL.labels(
            model_id="test-model",
            model_name="Test Model",
        ).inc()

        new_value = PREDICTIONS_TOTAL.labels(
            model_id="test-model",
            model_name="Test Model",
        )._value.get()

        assert new_value == initial + 1

    def test_drift_score_labels(self) -> None:
        """Drift score gauge has correct labels."""
        assert DRIFT_SCORE._labelnames == ("model_id", "model_name", "feature")

    def test_drift_score_set_value(self) -> None:
        """Drift score gauge can be set."""
        DRIFT_SCORE.labels(
            model_id="test-model",
            model_name="Test Model",
            feature="feature1",
        ).set(0.75)

        value = DRIFT_SCORE.labels(
            model_id="test-model",
            model_name="Test Model",
            feature="feature1",
        )._value.get()

        assert value == 0.75

    def test_drift_status_labels(self) -> None:
        """Drift status gauge has correct labels."""
        assert DRIFT_STATUS._labelnames == ("model_id", "model_name")

    def test_drift_status_set_value(self) -> None:
        """Drift status gauge can be set."""
        DRIFT_STATUS.labels(
            model_id="test-model",
            model_name="Test Model",
        ).set(1)

        value = DRIFT_STATUS.labels(
            model_id="test-model",
            model_name="Test Model",
        )._value.get()

        assert value == 1

    def test_alerts_total_labels(self) -> None:
        """Alerts gauge has correct labels."""
        assert ALERTS_TOTAL._labelnames == ("model_id", "severity", "acknowledged")

    def test_alerts_total_set_value(self) -> None:
        """Alerts gauge can be set."""
        ALERTS_TOTAL.labels(
            model_id="test-model",
            severity="warning",
            acknowledged="false",
        ).set(5)

        value = ALERTS_TOTAL.labels(
            model_id="test-model",
            severity="warning",
            acknowledged="false",
        )._value.get()

        assert value == 5

    def test_models_total_no_labels(self) -> None:
        """Models gauge has no labels."""
        assert MODELS_TOTAL._labelnames == ()

    def test_models_total_set_value(self) -> None:
        """Models gauge can be set."""
        MODELS_TOTAL.set(10)
        assert MODELS_TOTAL._value.get() == 10


class TestAPIMetrics:
    """Tests for API metric definitions."""

    def test_api_requests_total_labels(self) -> None:
        """API requests counter has correct labels."""
        assert API_REQUESTS_TOTAL._labelnames == ("endpoint", "method", "status")

    def test_api_requests_total_increment(self) -> None:
        """API requests counter can be incremented."""
        initial = API_REQUESTS_TOTAL.labels(
            endpoint="/models",
            method="GET",
            status="200",
        )._value.get()

        API_REQUESTS_TOTAL.labels(
            endpoint="/models",
            method="GET",
            status="200",
        ).inc()

        new_value = API_REQUESTS_TOTAL.labels(
            endpoint="/models",
            method="GET",
            status="200",
        )._value.get()

        assert new_value == initial + 1

    def test_api_request_duration_labels(self) -> None:
        """API request duration histogram has correct labels."""
        assert API_REQUEST_DURATION._labelnames == ("endpoint", "method")

    def test_api_request_duration_buckets(self) -> None:
        """API request duration histogram has expected buckets."""
        expected_buckets = [
            0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0
        ]
        assert list(API_REQUEST_DURATION._upper_bounds[:-1]) == expected_buckets

    def test_api_request_duration_observe(self) -> None:
        """API request duration histogram can observe values."""
        histogram = API_REQUEST_DURATION.labels(
            endpoint="/test",
            method="GET",
        )
        histogram.observe(0.1)
        # Check that sum increased (histogram internals)
        assert histogram._sum.get() >= 0.1

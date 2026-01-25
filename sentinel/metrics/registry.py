"""Prometheus metrics registry and metric definitions."""

from prometheus_client import (
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
)

# Create a custom registry to avoid conflicts with default metrics
_registry = CollectorRegistry()


def get_metrics_registry() -> CollectorRegistry:
    """Get the Prometheus metrics registry.

    Returns:
        The Prometheus CollectorRegistry instance.
    """
    return _registry


# =============================================================================
# Business Metrics
# =============================================================================

PREDICTIONS_TOTAL = Counter(
    "sentinel_predictions_total",
    "Total number of predictions logged",
    labelnames=["model_id", "model_name"],
    registry=_registry,
)

DRIFT_SCORE = Gauge(
    "sentinel_drift_score",
    "Current drift score for a feature",
    labelnames=["model_id", "model_name", "feature"],
    registry=_registry,
)

DRIFT_STATUS = Gauge(
    "sentinel_drift_status",
    "Current drift status (0=ok, 1=warning, 2=critical)",
    labelnames=["model_id", "model_name"],
    registry=_registry,
)

ALERTS_TOTAL = Gauge(
    "sentinel_alerts_total",
    "Total number of alerts",
    labelnames=["model_id", "severity", "acknowledged"],
    registry=_registry,
)

MODELS_TOTAL = Gauge(
    "sentinel_models_total",
    "Total number of registered models",
    registry=_registry,
)

# =============================================================================
# API Metrics
# =============================================================================

API_REQUESTS_TOTAL = Counter(
    "sentinel_api_requests_total",
    "Total number of API requests",
    labelnames=["endpoint", "method", "status"],
    registry=_registry,
)

API_REQUEST_DURATION = Histogram(
    "sentinel_api_request_duration_seconds",
    "API request duration in seconds",
    labelnames=["endpoint", "method"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
    registry=_registry,
)

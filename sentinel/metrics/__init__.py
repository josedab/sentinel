"""Prometheus metrics module for Sentinel."""

from sentinel.metrics.collectors import MetricsCollector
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

__all__ = [
    "MetricsCollector",
    "get_metrics_registry",
    "PREDICTIONS_TOTAL",
    "DRIFT_SCORE",
    "DRIFT_STATUS",
    "ALERTS_TOTAL",
    "MODELS_TOTAL",
    "API_REQUESTS_TOTAL",
    "API_REQUEST_DURATION",
]

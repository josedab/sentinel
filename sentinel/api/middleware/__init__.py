"""API middleware for Sentinel."""

from sentinel.api.middleware.request_metrics import RequestMetricsMiddleware

__all__ = ["RequestMetricsMiddleware"]

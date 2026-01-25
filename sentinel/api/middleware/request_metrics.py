"""Request metrics middleware for tracking API request statistics."""

import time
from collections.abc import Callable
from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from sentinel.metrics.registry import API_REQUEST_DURATION, API_REQUESTS_TOTAL


class RequestMetricsMiddleware(BaseHTTPMiddleware):
    """Middleware for tracking API request metrics.

    Records request count and duration for each endpoint.
    """

    # Endpoints to exclude from metrics
    EXCLUDED_PATHS = {"/metrics", "/health", "/ready"}

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Any],
    ) -> Response:
        """Process request and record metrics.

        Args:
            request: Incoming HTTP request.
            call_next: Next handler in chain.

        Returns:
            HTTP response.
        """
        path = request.url.path
        method = request.method

        # Skip metrics for excluded endpoints
        if path in self.EXCLUDED_PATHS:
            return await call_next(request)

        # Normalize path by removing IDs for better metric aggregation
        normalized_path = self._normalize_path(path)

        # Record request timing
        start_time = time.perf_counter()

        try:
            response = await call_next(request)
            status_code = response.status_code
        except Exception:
            status_code = 500
            raise
        finally:
            duration = time.perf_counter() - start_time

            # Record metrics
            API_REQUESTS_TOTAL.labels(
                endpoint=normalized_path,
                method=method,
                status=str(status_code),
            ).inc()

            API_REQUEST_DURATION.labels(
                endpoint=normalized_path,
                method=method,
            ).observe(duration)

        return response

    def _normalize_path(self, path: str) -> str:
        """Normalize path by replacing IDs with placeholders.

        This prevents high cardinality in metrics by grouping
        paths like /models/abc123 → /models/{id}

        Args:
            path: Original request path.

        Returns:
            Normalized path with ID placeholders.
        """
        parts = path.strip("/").split("/")
        normalized_parts = []

        # Track known resource types
        resource_endpoints = {"models", "predictions", "drift", "alerts"}

        for i, part in enumerate(parts):
            if i > 0 and parts[i - 1] in resource_endpoints:
                # This is likely an ID following a resource endpoint
                if self._looks_like_id(part):
                    normalized_parts.append("{id}")
                    continue
            normalized_parts.append(part)

        return "/" + "/".join(normalized_parts) if normalized_parts else "/"

    def _looks_like_id(self, part: str) -> bool:
        """Check if a path part looks like an ID.

        Args:
            part: Path segment to check.

        Returns:
            True if it looks like a UUID or numeric ID.
        """
        # Check for UUID format
        if len(part) == 36 and part.count("-") == 4:
            return True

        # Check for UUID without dashes
        if len(part) == 32 and part.isalnum():
            return True

        # Check for numeric IDs
        if part.isdigit():
            return True

        return False

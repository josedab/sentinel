"""Error handling and resilient client patterns for Sentinel.

This example demonstrates:
- Handling common API errors gracefully
- Implementing retry logic with backoff
- Circuit breaker pattern for resilience
- Graceful degradation strategies
- Logging and monitoring integration
"""

import asyncio
import logging
import random
from datetime import datetime
from functools import wraps
from typing import Any, Callable, TypeVar

from sentinel.sdk import SentinelClient, AsyncSentinelClient
from sentinel.core.models import Feature
from sentinel.core.types import DataType
from sentinel.exceptions import (
    SentinelError,
    APIError,
    ConnectionError as SentinelConnectionError,
    ModelNotFoundError,
    ReferenceDataNotFoundError,
    InsufficientDataError,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("sentinel.example")

T = TypeVar("T")


# === Retry Decorator with Exponential Backoff ===

def retry_with_backoff(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 30.0,
    exponential_base: float = 2.0,
    retryable_exceptions: tuple = (SentinelConnectionError, APIError),
) -> Callable:
    """Decorator for retrying operations with exponential backoff.

    Args:
        max_retries: Maximum number of retry attempts.
        base_delay: Initial delay between retries in seconds.
        max_delay: Maximum delay between retries.
        exponential_base: Base for exponential backoff calculation.
        retryable_exceptions: Exceptions that should trigger a retry.

    Returns:
        Decorated function.
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> T:
            last_exception = None
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except retryable_exceptions as e:
                    last_exception = e
                    if attempt < max_retries:
                        delay = min(
                            base_delay * (exponential_base ** attempt),
                            max_delay,
                        )
                        # Add jitter to prevent thundering herd
                        delay *= (0.5 + random.random())
                        logger.warning(
                            f"Attempt {attempt + 1}/{max_retries + 1} failed: {e}. "
                            f"Retrying in {delay:.2f}s..."
                        )
                        import time
                        time.sleep(delay)
                    else:
                        logger.error(f"All {max_retries + 1} attempts failed")

            raise last_exception

        @wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> T:
            last_exception = None
            for attempt in range(max_retries + 1):
                try:
                    return await func(*args, **kwargs)
                except retryable_exceptions as e:
                    last_exception = e
                    if attempt < max_retries:
                        delay = min(
                            base_delay * (exponential_base ** attempt),
                            max_delay,
                        )
                        delay *= (0.5 + random.random())
                        logger.warning(
                            f"Attempt {attempt + 1}/{max_retries + 1} failed: {e}. "
                            f"Retrying in {delay:.2f}s..."
                        )
                        await asyncio.sleep(delay)
                    else:
                        logger.error(f"All {max_retries + 1} attempts failed")

            raise last_exception

        # Return appropriate wrapper based on function type
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper

    return decorator


# === Circuit Breaker Pattern ===

class CircuitBreaker:
    """Circuit breaker for protecting against cascading failures.

    States:
    - CLOSED: Normal operation, requests pass through
    - OPEN: Failures exceeded threshold, requests fail fast
    - HALF_OPEN: Testing if service has recovered
    """

    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,
        half_open_requests: int = 3,
    ) -> None:
        """Initialize circuit breaker.

        Args:
            failure_threshold: Failures before opening circuit.
            recovery_timeout: Seconds before trying half-open.
            half_open_requests: Successful requests to close circuit.
        """
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.half_open_requests = half_open_requests

        self._state = self.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._last_failure_time: datetime | None = None

    @property
    def state(self) -> str:
        """Get current circuit state, checking for recovery."""
        if self._state == self.OPEN and self._last_failure_time:
            elapsed = (datetime.now() - self._last_failure_time).total_seconds()
            if elapsed >= self.recovery_timeout:
                self._state = self.HALF_OPEN
                self._success_count = 0
                logger.info("Circuit breaker entering HALF_OPEN state")
        return self._state

    def record_success(self) -> None:
        """Record a successful operation."""
        self._failure_count = 0
        if self._state == self.HALF_OPEN:
            self._success_count += 1
            if self._success_count >= self.half_open_requests:
                self._state = self.CLOSED
                logger.info("Circuit breaker CLOSED after recovery")

    def record_failure(self) -> None:
        """Record a failed operation."""
        self._failure_count += 1
        self._last_failure_time = datetime.now()

        if self._state == self.HALF_OPEN:
            self._state = self.OPEN
            logger.warning("Circuit breaker OPEN (failed during half-open)")
        elif self._failure_count >= self.failure_threshold:
            self._state = self.OPEN
            logger.warning(
                f"Circuit breaker OPEN after {self._failure_count} failures"
            )

    def can_execute(self) -> bool:
        """Check if operation should proceed."""
        current_state = self.state
        if current_state == self.CLOSED:
            return True
        if current_state == self.HALF_OPEN:
            return True
        return False


class CircuitBreakerError(SentinelError):
    """Raised when circuit breaker is open."""

    def __init__(self) -> None:
        super().__init__("Circuit breaker is open - service unavailable")


# === Resilient Client Wrapper ===

class ResilientSentinelClient:
    """A resilient wrapper around SentinelClient with error handling.

    Features:
    - Automatic retries with exponential backoff
    - Circuit breaker protection
    - Graceful degradation options
    - Comprehensive error logging
    """

    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        api_key: str | None = None,
        enable_circuit_breaker: bool = True,
    ) -> None:
        """Initialize resilient client.

        Args:
            base_url: API base URL.
            api_key: Optional API key.
            enable_circuit_breaker: Whether to use circuit breaker.
        """
        self._client = SentinelClient(base_url, api_key)
        self._circuit_breaker = CircuitBreaker() if enable_circuit_breaker else None

    def _check_circuit(self) -> None:
        """Check circuit breaker state before operation."""
        if self._circuit_breaker and not self._circuit_breaker.can_execute():
            raise CircuitBreakerError()

    def _record_success(self) -> None:
        """Record successful operation."""
        if self._circuit_breaker:
            self._circuit_breaker.record_success()

    def _record_failure(self) -> None:
        """Record failed operation."""
        if self._circuit_breaker:
            self._circuit_breaker.record_failure()

    @retry_with_backoff(max_retries=3)
    def health_check(self) -> dict[str, Any]:
        """Check API health with retries."""
        self._check_circuit()
        try:
            result = self._client.health_check()
            self._record_success()
            return result
        except Exception as e:
            self._record_failure()
            raise

    @retry_with_backoff(max_retries=3)
    def register_model(
        self,
        name: str,
        version: str = "1.0.0",
        **kwargs: Any,
    ) -> Any:
        """Register model with retries."""
        self._check_circuit()
        try:
            result = self._client.register_model(name, version, **kwargs)
            self._record_success()
            logger.info(f"Registered model: {name}")
            return result
        except Exception as e:
            self._record_failure()
            raise

    @retry_with_backoff(max_retries=2)
    def log_prediction(
        self,
        model_id: str,
        features: dict[str, Any],
        prediction: Any,
        **kwargs: Any,
    ) -> str | None:
        """Log prediction with retries and graceful degradation.

        If logging fails after retries, returns None instead of raising.
        This allows the main application to continue even if monitoring fails.
        """
        self._check_circuit()
        try:
            result = self._client.log_prediction(
                model_id=model_id,
                features=features,
                prediction=prediction,
                **kwargs,
            )
            self._record_success()
            return result
        except Exception as e:
            self._record_failure()
            # Graceful degradation: log error but don't fail
            logger.error(f"Failed to log prediction: {e}")
            return None

    def get_drift_status_safe(
        self,
        model_id: str,
        default: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Get drift status with fallback to default.

        Args:
            model_id: Model identifier.
            default: Default value if API fails.

        Returns:
            Drift status or default value.
        """
        try:
            self._check_circuit()
            result = self._client.get_drift_status(model_id)
            self._record_success()
            return result
        except ModelNotFoundError:
            logger.warning(f"Model not found: {model_id}")
            return default or {"status": "unknown", "error": "model_not_found"}
        except ReferenceDataNotFoundError:
            logger.warning(f"No reference data for model: {model_id}")
            return default or {"status": "unknown", "error": "no_reference_data"}
        except CircuitBreakerError:
            logger.warning("Circuit breaker open, returning default")
            return default or {"status": "unknown", "error": "circuit_open"}
        except Exception as e:
            self._record_failure()
            logger.error(f"Error getting drift status: {e}")
            return default or {"status": "unknown", "error": str(e)}


# === Demo Functions ===

def demo_error_handling() -> None:
    """Demonstrate various error handling scenarios."""
    print("\n=== Error Handling Scenarios ===\n")

    client = SentinelClient("http://localhost:8000")

    # Scenario 1: Handle connection errors
    print("1. Connection Error Handling:")
    try:
        bad_client = SentinelClient("http://nonexistent-host:9999")
        bad_client.health_check()
    except SentinelConnectionError as e:
        print(f"   Caught connection error: {e}")
        print(f"   URL: {e.url}, Reason: {e.reason}")

    # Scenario 2: Handle model not found
    print("\n2. Model Not Found Handling:")
    try:
        client.get_drift_status("nonexistent-model-id")
    except ModelNotFoundError as e:
        print(f"   Caught model not found: {e}")
        print(f"   Model ID: {e.model_id}")
    except SentinelConnectionError:
        print("   (API not running - skipping)")

    # Scenario 3: Handle API errors
    print("\n3. API Error Handling:")
    try:
        # This would cause a validation error
        client.register_model(name="", version="")  # Empty values
    except APIError as e:
        print(f"   Caught API error: {e}")
        print(f"   Status code: {e.status_code}")
    except SentinelConnectionError:
        print("   (API not running - skipping)")

    # Scenario 4: Generic Sentinel error handling
    print("\n4. Generic Error Handling:")
    try:
        raise InsufficientDataError(required=100, available=10)
    except SentinelError as e:
        print(f"   Caught Sentinel error: {e}")
        print(f"   Details: {e.details}")


def demo_resilient_client() -> None:
    """Demonstrate resilient client with circuit breaker."""
    print("\n=== Resilient Client Demo ===\n")

    client = ResilientSentinelClient("http://localhost:8000")

    # Check circuit breaker state
    if client._circuit_breaker:
        print(f"Circuit breaker state: {client._circuit_breaker.state}")

    # Safe drift status check
    print("\nSafe drift status check (with fallback):")
    status = client.get_drift_status_safe(
        "some-model",
        default={"status": "default", "score": 0.0},
    )
    print(f"  Result: {status}")


def demo_retry_pattern() -> None:
    """Demonstrate retry pattern with backoff."""
    print("\n=== Retry Pattern Demo ===\n")

    call_count = 0

    @retry_with_backoff(max_retries=3, base_delay=0.5)
    def flaky_operation() -> str:
        nonlocal call_count
        call_count += 1
        if call_count < 3:
            raise SentinelConnectionError("test", "simulated failure")
        return "success"

    print("Calling flaky operation (fails twice, succeeds third time):")
    try:
        result = flaky_operation()
        print(f"  Final result: {result} (after {call_count} attempts)")
    except Exception as e:
        print(f"  Failed after all retries: {e}")


def demo_circuit_breaker() -> None:
    """Demonstrate circuit breaker pattern."""
    print("\n=== Circuit Breaker Demo ===\n")

    breaker = CircuitBreaker(failure_threshold=3, recovery_timeout=5.0)

    print("Initial state:", breaker.state)

    # Simulate failures
    print("\nSimulating 3 failures:")
    for i in range(3):
        breaker.record_failure()
        print(f"  Failure {i + 1}: state = {breaker.state}")

    print("\nCircuit is now OPEN - requests would fail fast")
    print(f"Can execute: {breaker.can_execute()}")

    # Simulate recovery
    print("\nWaiting for recovery timeout...")
    import time
    time.sleep(0.1)  # In real code, this would be the recovery_timeout

    # Force transition to half-open for demo
    breaker._last_failure_time = datetime.now()
    breaker._last_failure_time = breaker._last_failure_time.replace(
        second=breaker._last_failure_time.second - 60
    )

    print(f"After timeout: state = {breaker.state}")

    # Record successes
    print("\nRecording successful requests:")
    for i in range(3):
        breaker.record_success()
        print(f"  Success {i + 1}: state = {breaker.state}")


def main() -> None:
    """Run error handling examples."""
    print("=== Sentinel Error Handling Example ===")

    demo_error_handling()
    demo_retry_pattern()
    demo_circuit_breaker()
    demo_resilient_client()

    print("\n=== Error handling example completed ===")
    print("\nKey patterns demonstrated:")
    print("  - Specific exception handling (ModelNotFoundError, APIError, etc.)")
    print("  - Retry with exponential backoff and jitter")
    print("  - Circuit breaker for failure isolation")
    print("  - Graceful degradation with fallback values")


if __name__ == "__main__":
    main()

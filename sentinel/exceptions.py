"""Custom exceptions for Sentinel."""

__all__ = [
    "SentinelError",
    "ConfigurationError",
    "ValidationError",
    "StorageError",
    "ModelNotFoundError",
    "ReferenceDataNotFoundError",
    "DriftDetectionError",
    "InsufficientDataError",
    "AlertError",
    "AlertChannelError",
    "APIError",
    "SDKError",
    "ConnectionError",
]


class SentinelError(Exception):
    """Base exception for all Sentinel errors."""

    def __init__(self, message: str, details: dict | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}

    def __str__(self) -> str:
        if self.details:
            return f"{self.message} - {self.details}"
        return self.message


class ConfigurationError(SentinelError):
    """Raised when there's a configuration problem."""

    pass


class ValidationError(SentinelError):
    """Raised when data validation fails."""

    pass


class StorageError(SentinelError):
    """Raised when storage operations fail."""

    pass


class ModelNotFoundError(SentinelError):
    """Raised when a requested model is not found."""

    def __init__(self, model_id: str) -> None:
        super().__init__(f"Model not found: {model_id}", {"model_id": model_id})
        self.model_id = model_id


class ReferenceDataNotFoundError(SentinelError):
    """Raised when reference data for a model is not found."""

    def __init__(self, model_id: str) -> None:
        super().__init__(
            f"Reference data not found for model: {model_id}",
            {"model_id": model_id},
        )
        self.model_id = model_id


class DriftDetectionError(SentinelError):
    """Raised when drift detection fails."""

    pass


class InsufficientDataError(DriftDetectionError):
    """Raised when there's not enough data for drift detection."""

    def __init__(self, required: int, available: int) -> None:
        super().__init__(
            f"Insufficient data for drift detection: need {required}, have {available}",
            {"required": required, "available": available},
        )
        self.required = required
        self.available = available


class AlertError(SentinelError):
    """Raised when alert operations fail."""

    pass


class AlertChannelError(AlertError):
    """Raised when an alert channel fails to send."""

    def __init__(self, channel: str, reason: str) -> None:
        super().__init__(
            f"Alert channel '{channel}' failed: {reason}",
            {"channel": channel, "reason": reason},
        )
        self.channel = channel
        self.reason = reason


class APIError(SentinelError):
    """Raised for API-related errors."""

    def __init__(self, message: str, status_code: int = 500) -> None:
        super().__init__(message, {"status_code": status_code})
        self.status_code = status_code


class SDKError(SentinelError):
    """Raised for SDK client errors."""

    pass


class ConnectionError(SDKError):
    """Raised when SDK cannot connect to the API."""

    def __init__(self, url: str, reason: str) -> None:
        super().__init__(
            f"Failed to connect to {url}: {reason}",
            {"url": url, "reason": reason},
        )
        self.url = url
        self.reason = reason

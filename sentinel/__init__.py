"""Sentinel - Real-time ML Monitoring Platform.

A production-ready framework for detecting data drift, feature drift,
and prediction distribution changes in ML models.
"""

from sentinel.core.config import SentinelConfig
from sentinel.core.models import (
    Alert,
    DriftReport,
    DriftResult,
    Feature,
    ModelConfig,
    Prediction,
    ReferenceDataset,
)
from sentinel.core.types import AlertSeverity, DataType, DriftStatus
from sentinel.exceptions import (
    AlertError,
    ConfigurationError,
    DriftDetectionError,
    ModelNotFoundError,
    SentinelError,
    StorageError,
    ValidationError,
)
from sentinel.sdk.client import SentinelClient
from sentinel.sdk.async_client import AsyncSentinelClient

__version__ = "0.1.0"

__all__ = [
    # Version
    "__version__",
    # Config
    "SentinelConfig",
    # SDK Clients
    "SentinelClient",
    "AsyncSentinelClient",
    # Models
    "Alert",
    "DriftReport",
    "DriftResult",
    "Feature",
    "ModelConfig",
    "Prediction",
    "ReferenceDataset",
    # Types
    "AlertSeverity",
    "DataType",
    "DriftStatus",
    # Exceptions
    "AlertError",
    "ConfigurationError",
    "DriftDetectionError",
    "ModelNotFoundError",
    "SentinelError",
    "StorageError",
    "ValidationError",
]

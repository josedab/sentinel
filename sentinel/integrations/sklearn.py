"""Scikit-learn integration for Sentinel.

This module provides seamless integration with scikit-learn
models for automated monitoring.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from functools import wraps
from typing import Any, Callable
from uuid import uuid4

import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class PredictionRecord:
    """Record of a single prediction.

    Attributes:
        prediction_id: Unique identifier.
        model_id: Model identifier.
        features: Input features.
        prediction: Model output.
        timestamp: Prediction timestamp.
    """

    prediction_id: str
    model_id: str
    features: dict[str, Any]
    prediction: Any
    timestamp: datetime = field(default_factory=datetime.utcnow)
    probabilities: list[float] | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class SklearnMonitor:
    """Monitor for scikit-learn models.

    Tracks predictions, extracts features, and sends
    data to Sentinel for drift monitoring.

    Example:
        ```python
        from sentinel.integrations.sklearn import SklearnMonitor

        # Create monitor
        monitor = SklearnMonitor(
            model_id="my-classifier",
            sentinel_client=client,
            feature_names=["age", "income", "score"],
        )

        # Monitor predictions
        monitor.track_prediction(X, model.predict(X))

        # Or wrap the model
        wrapped = monitor.wrap(model)
        predictions = wrapped.predict(X)  # Automatically tracked
        ```
    """

    def __init__(
        self,
        model_id: str,
        sentinel_client: Any = None,
        feature_names: list[str] | None = None,
        track_probabilities: bool = True,
        sample_rate: float = 1.0,
        batch_size: int = 100,
    ) -> None:
        """Initialize sklearn monitor.

        Args:
            model_id: Model identifier in Sentinel.
            sentinel_client: Sentinel SDK client.
            feature_names: Names for feature columns.
            track_probabilities: Whether to track class probabilities.
            sample_rate: Fraction of predictions to track (0-1).
            batch_size: Batch size for sending to Sentinel.
        """
        self.model_id = model_id
        self.client = sentinel_client
        self.feature_names = feature_names
        self.track_probabilities = track_probabilities
        self.sample_rate = sample_rate
        self.batch_size = batch_size

        self._buffer: list[PredictionRecord] = []
        self._prediction_count = 0
        self._tracked_count = 0

    def track_prediction(
        self,
        X: Any,
        prediction: Any,
        probabilities: Any | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> PredictionRecord | None:
        """Track a prediction.

        Args:
            X: Input features (single sample or batch).
            prediction: Model prediction(s).
            probabilities: Optional class probabilities.
            metadata: Additional metadata.

        Returns:
            PredictionRecord if tracked, None if sampled out.
        """
        self._prediction_count += 1

        # Apply sampling
        if self.sample_rate < 1.0:
            if np.random.random() > self.sample_rate:
                return None

        # Handle batch vs single
        X_array = np.atleast_2d(X)
        predictions = np.atleast_1d(prediction)
        probs = np.atleast_2d(probabilities) if probabilities is not None else None

        records = []
        for i in range(len(X_array)):
            features = self._extract_features(X_array[i])
            record = PredictionRecord(
                prediction_id=str(uuid4()),
                model_id=self.model_id,
                features=features,
                prediction=self._convert_prediction(predictions[i] if i < len(predictions) else predictions[0]),
                probabilities=probs[i].tolist() if probs is not None else None,
                metadata=metadata or {},
            )
            records.append(record)
            self._buffer.append(record)
            self._tracked_count += 1

        # Flush if buffer is full
        if len(self._buffer) >= self.batch_size:
            self._flush_buffer()

        return records[0] if len(records) == 1 else None

    def _extract_features(self, X: Any) -> dict[str, Any]:
        """Extract features as dictionary.

        Args:
            X: Feature array.

        Returns:
            Dictionary of feature name to value.
        """
        X_flat = np.atleast_1d(X).flatten()

        if self.feature_names:
            return {
                name: float(X_flat[i]) if i < len(X_flat) else None
                for i, name in enumerate(self.feature_names)
            }
        else:
            return {
                f"feature_{i}": float(v)
                for i, v in enumerate(X_flat)
            }

    def _convert_prediction(self, pred: Any) -> Any:
        """Convert prediction to serializable format.

        Args:
            pred: Raw prediction.

        Returns:
            Serializable prediction.
        """
        if isinstance(pred, np.ndarray):
            return pred.tolist()
        if isinstance(pred, (np.integer, np.floating)):
            return pred.item()
        return pred

    def _flush_buffer(self) -> None:
        """Send buffered predictions to Sentinel."""
        if not self._buffer:
            return

        if self.client:
            try:
                predictions = [
                    {
                        "model_id": r.model_id,
                        "features": r.features,
                        "prediction": r.prediction,
                        "timestamp": r.timestamp.isoformat(),
                    }
                    for r in self._buffer
                ]
                self.client.log_predictions(predictions)
            except Exception as e:
                logger.error(f"Failed to send predictions to Sentinel: {e}")

        self._buffer = []

    def flush(self) -> None:
        """Manually flush buffer."""
        self._flush_buffer()

    def wrap(self, model: Any) -> "SklearnModelWrapper":
        """Wrap a sklearn model for automatic monitoring.

        Args:
            model: Scikit-learn model.

        Returns:
            Wrapped model with monitoring.
        """
        return SklearnModelWrapper(model, self)

    def get_stats(self) -> dict[str, Any]:
        """Get monitoring statistics.

        Returns:
            Statistics dictionary.
        """
        return {
            "model_id": self.model_id,
            "total_predictions": self._prediction_count,
            "tracked_predictions": self._tracked_count,
            "sample_rate": self.sample_rate,
            "buffer_size": len(self._buffer),
        }

    def set_reference_data(
        self,
        X: Any,
        y: Any | None = None,
    ) -> None:
        """Set reference data for drift detection.

        Args:
            X: Reference feature data.
            y: Optional reference labels.
        """
        if self.client:
            X_array = np.atleast_2d(X)
            features = [self._extract_features(row) for row in X_array]

            try:
                self.client.set_reference_data(
                    model_id=self.model_id,
                    features=features,
                    labels=y.tolist() if y is not None else None,
                )
            except Exception as e:
                logger.error(f"Failed to set reference data: {e}")


class SklearnModelWrapper:
    """Wrapper for sklearn models with automatic monitoring.

    Wraps a scikit-learn model to automatically track predictions
    through the Sentinel monitor.

    Example:
        ```python
        monitor = SklearnMonitor(model_id="my-model", client=client)
        wrapped = SklearnModelWrapper(model, monitor)

        # Predictions are automatically tracked
        predictions = wrapped.predict(X_test)
        probabilities = wrapped.predict_proba(X_test)
        ```
    """

    def __init__(
        self,
        model: Any,
        monitor: SklearnMonitor,
    ) -> None:
        """Initialize wrapper.

        Args:
            model: Scikit-learn model.
            monitor: Sentinel monitor.
        """
        self._model = model
        self._monitor = monitor

    def predict(self, X: Any, **kwargs: Any) -> Any:
        """Make prediction and track.

        Args:
            X: Input features.
            **kwargs: Additional arguments.

        Returns:
            Model predictions.
        """
        predictions = self._model.predict(X, **kwargs)

        # Get probabilities if available
        probabilities = None
        if self._monitor.track_probabilities and hasattr(self._model, "predict_proba"):
            try:
                probabilities = self._model.predict_proba(X)
            except Exception:
                pass

        self._monitor.track_prediction(X, predictions, probabilities)
        return predictions

    def predict_proba(self, X: Any, **kwargs: Any) -> Any:
        """Make probability prediction and track.

        Args:
            X: Input features.
            **kwargs: Additional arguments.

        Returns:
            Class probabilities.
        """
        probabilities = self._model.predict_proba(X, **kwargs)
        predictions = probabilities.argmax(axis=1)

        self._monitor.track_prediction(X, predictions, probabilities)
        return probabilities

    def fit(self, X: Any, y: Any, **kwargs: Any) -> "SklearnModelWrapper":
        """Fit the model and optionally set reference data.

        Args:
            X: Training features.
            y: Training labels.
            **kwargs: Additional arguments.

        Returns:
            Self for chaining.
        """
        self._model.fit(X, y, **kwargs)

        # Automatically set reference data
        self._monitor.set_reference_data(X, y)

        return self

    def __getattr__(self, name: str) -> Any:
        """Delegate to wrapped model.

        Args:
            name: Attribute name.

        Returns:
            Attribute from wrapped model.
        """
        return getattr(self._model, name)


def monitor_sklearn_model(
    model_id: str,
    sentinel_client: Any = None,
    feature_names: list[str] | None = None,
    sample_rate: float = 1.0,
) -> Callable[[Any], SklearnModelWrapper]:
    """Decorator to monitor sklearn model predictions.

    Args:
        model_id: Model identifier.
        sentinel_client: Sentinel client.
        feature_names: Feature names.
        sample_rate: Sampling rate.

    Returns:
        Decorator function.

    Example:
        ```python
        @monitor_sklearn_model("my-classifier", client)
        def get_model():
            return RandomForestClassifier().fit(X_train, y_train)

        model = get_model()  # Returns wrapped model
        ```
    """
    def decorator(model_or_func: Any) -> Any:
        monitor = SklearnMonitor(
            model_id=model_id,
            sentinel_client=sentinel_client,
            feature_names=feature_names,
            sample_rate=sample_rate,
        )

        # If it's a function, wrap its return value
        if callable(model_or_func) and not hasattr(model_or_func, "predict"):
            @wraps(model_or_func)
            def wrapper(*args: Any, **kwargs: Any) -> SklearnModelWrapper:
                model = model_or_func(*args, **kwargs)
                return SklearnModelWrapper(model, monitor)
            return wrapper

        # If it's already a model, wrap directly
        return SklearnModelWrapper(model_or_func, monitor)

    return decorator

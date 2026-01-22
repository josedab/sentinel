"""TensorFlow/Keras integration for Sentinel.

This module provides seamless integration with TensorFlow
and Keras models for automated monitoring.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable
from uuid import uuid4

import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class EpochMetrics:
    """Metrics for a training epoch.

    Attributes:
        epoch: Epoch number.
        metrics: Metric values (loss, accuracy, etc.).
        val_metrics: Validation metric values.
        timestamp: Epoch completion time.
    """

    epoch: int
    metrics: dict[str, float] = field(default_factory=dict)
    val_metrics: dict[str, float] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    duration_seconds: float | None = None


@dataclass
class TFPredictionRecord:
    """Record of a TensorFlow model prediction.

    Attributes:
        prediction_id: Unique identifier.
        model_id: Model identifier.
        input_shape: Input tensor shape.
        output_shape: Output tensor shape.
        predictions: Prediction values.
        timestamp: Prediction timestamp.
    """

    prediction_id: str
    model_id: str
    input_shape: tuple[int, ...]
    output_shape: tuple[int, ...]
    predictions: list[Any] | None = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    latency_ms: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class TensorFlowMonitor:
    """Monitor for TensorFlow/Keras models.

    Tracks training metrics, predictions, and model performance
    for Sentinel monitoring.

    Example:
        ```python
        from sentinel.integrations.tensorflow import TensorFlowMonitor

        monitor = TensorFlowMonitor(
            model_id="my-keras-model",
            sentinel_client=client,
        )

        # Track predictions
        predictions = model.predict(X_test)
        monitor.log_predictions(X_test, predictions)

        # Or use the callback
        callback = monitor.create_callback()
        model.fit(X_train, y_train, callbacks=[callback])
        ```
    """

    def __init__(
        self,
        model_id: str,
        sentinel_client: Any = None,
        feature_names: list[str] | None = None,
        track_weights: bool = False,
        sample_rate: float = 1.0,
        batch_size: int = 100,
    ) -> None:
        """Initialize TensorFlow monitor.

        Args:
            model_id: Model identifier in Sentinel.
            sentinel_client: Sentinel SDK client.
            feature_names: Names for input features.
            track_weights: Whether to track weight statistics.
            sample_rate: Fraction of predictions to track.
            batch_size: Batch size for sending to Sentinel.
        """
        self.model_id = model_id
        self.client = sentinel_client
        self.feature_names = feature_names
        self.track_weights = track_weights
        self.sample_rate = sample_rate
        self.batch_size = batch_size

        self._epoch_metrics: list[EpochMetrics] = []
        self._prediction_buffer: list[TFPredictionRecord] = []
        self._prediction_count = 0

    def log_predictions(
        self,
        inputs: Any,
        predictions: Any,
        latency_ms: float | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> TFPredictionRecord | None:
        """Log prediction(s).

        Args:
            inputs: Input data.
            predictions: Model predictions.
            latency_ms: Prediction latency.
            metadata: Additional metadata.

        Returns:
            Prediction record if tracked.
        """
        self._prediction_count += 1

        # Apply sampling
        if self.sample_rate < 1.0:
            if np.random.random() > self.sample_rate:
                return None

        inputs_arr = np.array(inputs)
        preds_arr = np.array(predictions)

        # For small outputs, include values
        values = None
        if preds_arr.size <= 100:
            values = preds_arr.tolist()

        record = TFPredictionRecord(
            prediction_id=str(uuid4()),
            model_id=self.model_id,
            input_shape=inputs_arr.shape,
            output_shape=preds_arr.shape,
            predictions=values,
            latency_ms=latency_ms,
            metadata=metadata or {},
        )

        self._prediction_buffer.append(record)

        if len(self._prediction_buffer) >= self.batch_size:
            self._flush_predictions()

        return record

    def log_epoch(
        self,
        epoch: int,
        metrics: dict[str, float],
        val_metrics: dict[str, float] | None = None,
        duration_seconds: float | None = None,
    ) -> EpochMetrics:
        """Log epoch metrics.

        Args:
            epoch: Epoch number.
            metrics: Training metrics.
            val_metrics: Validation metrics.
            duration_seconds: Epoch duration.

        Returns:
            EpochMetrics record.
        """
        record = EpochMetrics(
            epoch=epoch,
            metrics=metrics,
            val_metrics=val_metrics or {},
            duration_seconds=duration_seconds,
        )
        self._epoch_metrics.append(record)

        if self.client:
            try:
                self.client.log_epoch_metrics(
                    model_id=self.model_id,
                    epoch=epoch,
                    metrics=metrics,
                    val_metrics=val_metrics,
                )
            except Exception as e:
                logger.error(f"Failed to log epoch metrics: {e}")

        return record

    def _flush_predictions(self) -> None:
        """Send predictions to Sentinel."""
        if not self._prediction_buffer:
            return

        if self.client:
            try:
                records = [
                    {
                        "model_id": r.model_id,
                        "input_shape": r.input_shape,
                        "output_shape": r.output_shape,
                        "predictions": r.predictions,
                        "latency_ms": r.latency_ms,
                        "timestamp": r.timestamp.isoformat(),
                    }
                    for r in self._prediction_buffer
                ]
                self.client.log_predictions(records)
            except Exception as e:
                logger.error(f"Failed to send predictions: {e}")

        self._prediction_buffer = []

    def flush(self) -> None:
        """Flush all buffers."""
        self._flush_predictions()

    def create_callback(self) -> "SentinelKerasCallback":
        """Create a Keras callback for this monitor.

        Returns:
            Keras callback.
        """
        return SentinelKerasCallback(self)

    def log_weights(self, model: Any) -> dict[str, dict[str, float]]:
        """Log weight statistics.

        Args:
            model: Keras model.

        Returns:
            Weight statistics per layer.
        """
        if not self.track_weights:
            return {}

        weight_stats = {}
        for layer in model.layers:
            weights = layer.get_weights()
            if weights:
                for i, w in enumerate(weights):
                    name = f"{layer.name}/weight_{i}"
                    weight_stats[name] = {
                        "mean": float(w.mean()),
                        "std": float(w.std()),
                        "min": float(w.min()),
                        "max": float(w.max()),
                        "norm": float(np.linalg.norm(w)),
                    }

        if self.client:
            try:
                self.client.log_weight_stats(self.model_id, weight_stats)
            except Exception as e:
                logger.error(f"Failed to log weights: {e}")

        return weight_stats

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

            # Extract features
            features = []
            for row in X_array[:1000]:  # Limit to 1000 samples
                if self.feature_names:
                    feature_dict = dict(zip(self.feature_names, row.flatten()))
                else:
                    feature_dict = {f"feature_{i}": float(v) for i, v in enumerate(row.flatten())}
                features.append(feature_dict)

            try:
                self.client.set_reference_data(
                    model_id=self.model_id,
                    features=features,
                    labels=y[:1000].tolist() if y is not None else None,
                )
            except Exception as e:
                logger.error(f"Failed to set reference data: {e}")

    def get_stats(self) -> dict[str, Any]:
        """Get monitoring statistics.

        Returns:
            Statistics dictionary.
        """
        return {
            "model_id": self.model_id,
            "total_predictions": self._prediction_count,
            "epochs_logged": len(self._epoch_metrics),
            "prediction_buffer_size": len(self._prediction_buffer),
            "sample_rate": self.sample_rate,
        }


class SentinelKerasCallback:
    """Keras callback for Sentinel monitoring.

    Automatically tracks training metrics and model performance
    during Keras model training.

    Example:
        ```python
        from sentinel.integrations.tensorflow import SentinelKerasCallback

        callback = SentinelKerasCallback(
            model_id="my-keras-model",
            sentinel_client=client,
        )

        model.fit(
            X_train, y_train,
            validation_data=(X_val, y_val),
            callbacks=[callback],
        )
        ```
    """

    def __init__(
        self,
        monitor: TensorFlowMonitor | None = None,
        model_id: str | None = None,
        sentinel_client: Any = None,
        log_weights: bool = False,
        log_predictions_on_epoch_end: bool = False,
        validation_data: tuple[Any, Any] | None = None,
    ) -> None:
        """Initialize callback.

        Args:
            monitor: Existing TensorFlowMonitor (optional).
            model_id: Model identifier (if not using existing monitor).
            sentinel_client: Sentinel client (if not using existing monitor).
            log_weights: Whether to log weight statistics.
            log_predictions_on_epoch_end: Whether to log predictions on validation data.
            validation_data: Validation data for predictions.
        """
        if monitor:
            self.monitor = monitor
        elif model_id:
            self.monitor = TensorFlowMonitor(
                model_id=model_id,
                sentinel_client=sentinel_client,
                track_weights=log_weights,
            )
        else:
            raise ValueError("Either monitor or model_id must be provided")

        self.log_weights = log_weights
        self.log_predictions_on_epoch_end = log_predictions_on_epoch_end
        self.validation_data = validation_data

        self._epoch_start_time: float | None = None
        self._model: Any = None

    def set_model(self, model: Any) -> None:
        """Set the model being trained.

        Args:
            model: Keras model.
        """
        self._model = model

    def on_train_begin(self, logs: dict[str, Any] | None = None) -> None:
        """Called at the start of training.

        Args:
            logs: Training logs.
        """
        logger.info(f"Started training for model {self.monitor.model_id}")

    def on_epoch_begin(
        self,
        epoch: int,
        logs: dict[str, Any] | None = None,
    ) -> None:
        """Called at the start of an epoch.

        Args:
            epoch: Current epoch.
            logs: Training logs.
        """
        import time

        self._epoch_start_time = time.perf_counter()

    def on_epoch_end(
        self,
        epoch: int,
        logs: dict[str, Any] | None = None,
    ) -> None:
        """Called at the end of an epoch.

        Args:
            epoch: Current epoch.
            logs: Training logs.
        """
        import time

        logs = logs or {}

        # Calculate duration
        duration = None
        if self._epoch_start_time:
            duration = time.perf_counter() - self._epoch_start_time

        # Separate train and val metrics
        train_metrics = {}
        val_metrics = {}
        for key, value in logs.items():
            if key.startswith("val_"):
                val_metrics[key[4:]] = float(value)
            else:
                train_metrics[key] = float(value)

        self.monitor.log_epoch(
            epoch=epoch,
            metrics=train_metrics,
            val_metrics=val_metrics,
            duration_seconds=duration,
        )

        # Log weights if enabled
        if self.log_weights and self._model:
            self.monitor.log_weights(self._model)

        # Log predictions if enabled
        if self.log_predictions_on_epoch_end and self._model and self.validation_data:
            X_val, _ = self.validation_data
            start = time.perf_counter()
            predictions = self._model.predict(X_val[:100], verbose=0)
            latency = (time.perf_counter() - start) * 1000
            self.monitor.log_predictions(X_val[:100], predictions, latency_ms=latency)

    def on_train_end(self, logs: dict[str, Any] | None = None) -> None:
        """Called at the end of training.

        Args:
            logs: Training logs.
        """
        self.monitor.flush()
        logger.info(f"Finished training for model {self.monitor.model_id}")

    def on_batch_end(
        self,
        batch: int,
        logs: dict[str, Any] | None = None,
    ) -> None:
        """Called at the end of a training batch.

        Args:
            batch: Batch index.
            logs: Training logs.
        """
        # Optionally log batch-level metrics
        pass

    def on_predict_begin(self, logs: dict[str, Any] | None = None) -> None:
        """Called at the start of prediction.

        Args:
            logs: Prediction logs.
        """
        pass

    def on_predict_end(self, logs: dict[str, Any] | None = None) -> None:
        """Called at the end of prediction.

        Args:
            logs: Prediction logs.
        """
        self.monitor.flush()


class MonitoredModel:
    """Wrapper for Keras model with automatic monitoring.

    Wraps a Keras model to automatically track predictions.

    Example:
        ```python
        from sentinel.integrations.tensorflow import MonitoredModel

        monitored = MonitoredModel(model, monitor)
        predictions = monitored.predict(X_test)  # Automatically tracked
        ```
    """

    def __init__(
        self,
        model: Any,
        monitor: TensorFlowMonitor,
    ) -> None:
        """Initialize wrapper.

        Args:
            model: Keras model.
            monitor: TensorFlow monitor.
        """
        self._model = model
        self._monitor = monitor

    def predict(
        self,
        x: Any,
        **kwargs: Any,
    ) -> Any:
        """Make predictions with monitoring.

        Args:
            x: Input data.
            **kwargs: Additional arguments.

        Returns:
            Model predictions.
        """
        import time

        start = time.perf_counter()
        predictions = self._model.predict(x, **kwargs)
        latency = (time.perf_counter() - start) * 1000

        self._monitor.log_predictions(x, predictions, latency_ms=latency)
        return predictions

    def fit(
        self,
        x: Any,
        y: Any,
        callbacks: list[Any] | None = None,
        **kwargs: Any,
    ) -> Any:
        """Fit model with automatic callback.

        Args:
            x: Training features.
            y: Training labels.
            callbacks: Additional callbacks.
            **kwargs: Additional arguments.

        Returns:
            Training history.
        """
        callbacks = callbacks or []
        sentinel_callback = self._monitor.create_callback()
        callbacks.append(sentinel_callback)

        # Set reference data
        self._monitor.set_reference_data(x, y)

        return self._model.fit(x, y, callbacks=callbacks, **kwargs)

    def __getattr__(self, name: str) -> Any:
        """Delegate to wrapped model.

        Args:
            name: Attribute name.

        Returns:
            Attribute from wrapped model.
        """
        return getattr(self._model, name)


def monitor_tensorflow_model(
    model_id: str,
    sentinel_client: Any = None,
    sample_rate: float = 1.0,
) -> Callable[[Any], MonitoredModel]:
    """Decorator to monitor TensorFlow/Keras model.

    Args:
        model_id: Model identifier.
        sentinel_client: Sentinel client.
        sample_rate: Sampling rate.

    Returns:
        Decorator function.

    Example:
        ```python
        @monitor_tensorflow_model("my-model", client)
        def create_model():
            model = Sequential([...])
            model.compile(...)
            return model

        model = create_model()  # Returns monitored model
        ```
    """
    def decorator(model_or_func: Any) -> Any:
        monitor = TensorFlowMonitor(
            model_id=model_id,
            sentinel_client=sentinel_client,
            sample_rate=sample_rate,
        )

        # If it's a function, wrap its return value
        if callable(model_or_func) and not hasattr(model_or_func, "predict"):
            def wrapper(*args: Any, **kwargs: Any) -> MonitoredModel:
                model = model_or_func(*args, **kwargs)
                return MonitoredModel(model, monitor)
            return wrapper

        # If it's already a model, wrap directly
        return MonitoredModel(model_or_func, monitor)

    return decorator

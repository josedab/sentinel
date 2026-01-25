"""MLflow integration for Sentinel.

This module provides seamless integration with MLflow for automated
model monitoring, including registry sync, prediction tracking,
and drift metrics logging.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable
from uuid import uuid4

import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class MLflowModelInfo:
    """Information about an MLflow model.

    Attributes:
        name: Model name in MLflow registry.
        version: Model version.
        stage: Deployment stage (Staging, Production, etc.).
        sentinel_model_id: Corresponding Sentinel model ID.
        run_id: MLflow run ID.
    """

    name: str
    version: str
    stage: str | None = None
    sentinel_model_id: str | None = None
    run_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class MLflowIntegration:
    """Central integration manager for MLflow and Sentinel.

    Provides bidirectional sync between MLflow Model Registry and Sentinel,
    including automatic model registration and feature inference.

    Example:
        ```python
        from sentinel.integrations.mlflow import MLflowIntegration

        # Create integration
        integration = MLflowIntegration(
            mlflow_tracking_uri="http://localhost:5000",
            sentinel_client=sentinel_client,
        )

        # Sync models from MLflow registry to Sentinel
        synced_models = integration.sync_models(stage="Production")

        # Get monitoring status for MLflow model
        status = integration.get_drift_status("my-model")
        ```
    """

    def __init__(
        self,
        mlflow_tracking_uri: str,
        sentinel_client: Any,
        auto_register: bool = True,
        model_name_prefix: str = "",
    ) -> None:
        """Initialize MLflow integration.

        Args:
            mlflow_tracking_uri: MLflow tracking server URI.
            sentinel_client: Sentinel SDK client.
            auto_register: Whether to auto-register new models.
            model_name_prefix: Prefix for Sentinel model names.
        """
        try:
            import mlflow
            from mlflow.tracking import MlflowClient

            self.mlflow = mlflow
            mlflow.set_tracking_uri(mlflow_tracking_uri)
            self._mlflow_client = MlflowClient()
        except ImportError as e:
            raise ImportError(
                "MLflow is required for this integration. "
                "Install with: pip install mlflow"
            ) from e

        self.mlflow_tracking_uri = mlflow_tracking_uri
        self.sentinel_client = sentinel_client
        self.auto_register = auto_register
        self.model_name_prefix = model_name_prefix

        self._model_mapping: dict[str, MLflowModelInfo] = {}

    def sync_models(
        self,
        stage: str | None = None,
        name_filter: str | None = None,
    ) -> list[MLflowModelInfo]:
        """Sync models from MLflow registry to Sentinel.

        Args:
            stage: Filter by deployment stage (e.g., "Production").
            name_filter: Filter by model name (substring match).

        Returns:
            List of synced model information.
        """
        from mlflow.exceptions import MlflowException

        synced_models = []

        try:
            # List registered models
            registered_models = self._mlflow_client.search_registered_models()

            for rm in registered_models:
                # Apply name filter
                if name_filter and name_filter not in rm.name:
                    continue

                # Get model versions
                versions = self._mlflow_client.search_model_versions(
                    f"name='{rm.name}'"
                )

                for version in versions:
                    # Apply stage filter
                    if stage and version.current_stage != stage:
                        continue

                    # Create or update Sentinel model
                    model_info = self._sync_model_version(rm.name, version)
                    if model_info:
                        synced_models.append(model_info)
                        self._model_mapping[rm.name] = model_info

        except MlflowException as e:
            logger.error(f"MLflow error during sync: {e}")
            raise

        logger.info(f"Synced {len(synced_models)} models from MLflow")
        return synced_models

    def _sync_model_version(
        self,
        model_name: str,
        version: Any,
    ) -> MLflowModelInfo | None:
        """Sync a specific model version to Sentinel.

        Args:
            model_name: MLflow model name.
            version: MLflow model version object.

        Returns:
            Model info if synced, None otherwise.
        """
        sentinel_name = self._get_sentinel_name(model_name, version.version)

        # Try to get existing model in Sentinel
        existing_model = self.sentinel_client.get_model_by_name(sentinel_name)

        if existing_model:
            logger.debug(f"Model {sentinel_name} already exists in Sentinel")
            return MLflowModelInfo(
                name=model_name,
                version=version.version,
                stage=version.current_stage,
                sentinel_model_id=existing_model.id,
                run_id=version.run_id,
            )

        if not self.auto_register:
            return None

        # Infer features from model signature
        features = self._infer_features(version)

        # Determine prediction type
        prediction_type = self._infer_prediction_type(version)

        # Register in Sentinel
        try:
            model = self.sentinel_client.register_model(
                name=sentinel_name,
                version=version.version,
                description=f"MLflow model: {model_name} (stage: {version.current_stage})",
                features=features,
                prediction_type=prediction_type,
                metadata={
                    "mlflow_model_name": model_name,
                    "mlflow_version": version.version,
                    "mlflow_stage": version.current_stage,
                    "mlflow_run_id": version.run_id,
                },
            )

            logger.info(f"Registered MLflow model {model_name} as {sentinel_name}")

            return MLflowModelInfo(
                name=model_name,
                version=version.version,
                stage=version.current_stage,
                sentinel_model_id=model.id,
                run_id=version.run_id,
            )

        except Exception as e:
            logger.error(f"Failed to register model {sentinel_name}: {e}")
            return None

    def _get_sentinel_name(self, model_name: str, version: str) -> str:
        """Generate Sentinel model name from MLflow model.

        Args:
            model_name: MLflow model name.
            version: Model version.

        Returns:
            Sentinel model name.
        """
        base_name = f"{self.model_name_prefix}{model_name}" if self.model_name_prefix else model_name
        return f"{base_name}-v{version}"

    def _infer_features(self, version: Any) -> list[Any]:
        """Infer features from MLflow model signature.

        Args:
            version: MLflow model version.

        Returns:
            List of Feature objects.
        """
        from sentinel.core.models import Feature
        from sentinel.core.types import DataType

        features = []

        try:
            # Get run to access signature
            run = self._mlflow_client.get_run(version.run_id)

            # Try to get model from artifacts
            model_uri = f"models:/{version.name}/{version.version}"
            model_info = self.mlflow.models.get_model_info(model_uri)

            if model_info.signature and model_info.signature.inputs:
                for col in model_info.signature.inputs.inputs:
                    # Map MLflow types to Sentinel types
                    data_type = DataType.UNKNOWN
                    if hasattr(col, "type"):
                        type_str = str(col.type).lower()
                        if any(t in type_str for t in ["int", "long", "float", "double"]):
                            data_type = DataType.NUMERIC
                        elif any(t in type_str for t in ["string", "str"]):
                            data_type = DataType.CATEGORICAL

                    features.append(Feature(
                        name=col.name if hasattr(col, "name") else f"feature_{len(features)}",
                        data_type=data_type,
                    ))

        except Exception as e:
            logger.warning(f"Could not infer features from model signature: {e}")

        return features

    def _infer_prediction_type(self, version: Any) -> str:
        """Infer prediction type from model.

        Args:
            version: MLflow model version.

        Returns:
            Prediction type string.
        """
        try:
            model_uri = f"models:/{version.name}/{version.version}"
            model_info = self.mlflow.models.get_model_info(model_uri)

            if model_info.signature and model_info.signature.outputs:
                # Check output schema for classification indicators
                output = model_info.signature.outputs
                if hasattr(output, "inputs") and len(output.inputs) > 1:
                    return "classification"

        except Exception:
            pass

        return "classification"  # Default

    def get_model_info(self, mlflow_model_name: str) -> MLflowModelInfo | None:
        """Get Sentinel model info for an MLflow model.

        Args:
            mlflow_model_name: MLflow model name.

        Returns:
            Model info if found.
        """
        return self._model_mapping.get(mlflow_model_name)

    def get_drift_status(self, mlflow_model_name: str) -> dict[str, Any] | None:
        """Get drift status for an MLflow model.

        Args:
            mlflow_model_name: MLflow model name.

        Returns:
            Drift status or None.
        """
        model_info = self._model_mapping.get(mlflow_model_name)
        if not model_info or not model_info.sentinel_model_id:
            return None

        try:
            return self.sentinel_client.get_drift_status(model_info.sentinel_model_id)
        except Exception as e:
            logger.error(f"Failed to get drift status: {e}")
            return None

    def log_drift_to_mlflow(
        self,
        mlflow_model_name: str,
        run_id: str | None = None,
    ) -> None:
        """Log current drift metrics to MLflow.

        Args:
            mlflow_model_name: MLflow model name.
            run_id: Optional MLflow run ID.
        """
        status = self.get_drift_status(mlflow_model_name)
        if not status:
            return

        model_info = self._model_mapping.get(mlflow_model_name)
        target_run_id = run_id or (model_info.run_id if model_info else None)

        if not target_run_id:
            logger.warning(f"No run ID for model {mlflow_model_name}")
            return

        try:
            with self.mlflow.start_run(run_id=target_run_id):
                # Log overall drift metrics
                self.mlflow.log_metric("drift_score", status.get("overall_score", 0))

                # Log status as numeric (0=ok, 1=warning, 2=critical)
                status_map = {"ok": 0, "warning": 1, "critical": 2}
                status_value = status_map.get(status.get("overall_status", "ok"), 0)
                self.mlflow.log_metric("drift_status", status_value)

                # Log per-feature drift scores
                for result in status.get("feature_results", []):
                    metric_name = f"drift_score_{result['feature_name']}"
                    self.mlflow.log_metric(metric_name, result["drift_score"])

        except Exception as e:
            logger.error(f"Failed to log drift metrics to MLflow: {e}")


class MLflowModelMonitor:
    """Monitor for MLflow model predictions.

    Tracks predictions from deployed MLflow models and sends
    data to Sentinel for drift monitoring.

    Example:
        ```python
        from sentinel.integrations.mlflow import MLflowModelMonitor

        monitor = MLflowModelMonitor(
            mlflow_model_name="fraud-detector",
            sentinel_client=client,
        )

        # Track predictions
        monitor.track_prediction(features, prediction)

        # Or use with MLflow pyfunc
        model = mlflow.pyfunc.load_model("models:/fraud-detector/Production")
        wrapped = monitor.wrap(model)
        predictions = wrapped.predict(X)  # Automatically tracked
        ```
    """

    def __init__(
        self,
        mlflow_model_name: str,
        sentinel_client: Any,
        sentinel_model_id: str | None = None,
        feature_names: list[str] | None = None,
        sample_rate: float = 1.0,
        batch_size: int = 100,
    ) -> None:
        """Initialize MLflow model monitor.

        Args:
            mlflow_model_name: MLflow model name.
            sentinel_client: Sentinel SDK client.
            sentinel_model_id: Optional Sentinel model ID override.
            feature_names: Optional feature names.
            sample_rate: Fraction of predictions to track.
            batch_size: Batch size for sending to Sentinel.
        """
        self.mlflow_model_name = mlflow_model_name
        self.sentinel_client = sentinel_client
        self.sentinel_model_id = sentinel_model_id
        self.feature_names = feature_names
        self.sample_rate = sample_rate
        self.batch_size = batch_size

        self._buffer: list[dict[str, Any]] = []
        self._prediction_count = 0
        self._tracked_count = 0

        # Resolve Sentinel model ID if not provided
        if not self.sentinel_model_id:
            self._resolve_model_id()

    def _resolve_model_id(self) -> None:
        """Resolve Sentinel model ID from MLflow model name."""
        try:
            model = self.sentinel_client.get_model_by_name(self.mlflow_model_name)
            if model:
                self.sentinel_model_id = model.id
        except Exception:
            pass

    def track_prediction(
        self,
        features: dict[str, Any] | Any,
        prediction: Any,
        probabilities: list[float] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str | None:
        """Track a prediction.

        Args:
            features: Input features (dict or array).
            prediction: Model prediction.
            probabilities: Optional class probabilities.
            metadata: Additional metadata.

        Returns:
            Prediction ID if tracked, None if sampled out.
        """
        self._prediction_count += 1

        # Apply sampling
        if self.sample_rate < 1.0:
            if np.random.random() > self.sample_rate:
                return None

        if not self.sentinel_model_id:
            logger.warning(f"No Sentinel model ID for {self.mlflow_model_name}")
            return None

        # Convert features to dict if needed
        features_dict = self._convert_features(features)

        # Convert prediction
        pred_value = self._convert_value(prediction)

        # Create record
        record = {
            "model_id": self.sentinel_model_id,
            "features": features_dict,
            "prediction": pred_value,
            "prediction_proba": probabilities,
            "timestamp": datetime.utcnow().isoformat(),
            "metadata": {
                **(metadata or {}),
                "mlflow_model": self.mlflow_model_name,
            },
        }

        self._buffer.append(record)
        self._tracked_count += 1

        # Flush if buffer is full
        if len(self._buffer) >= self.batch_size:
            self._flush_buffer()

        return str(uuid4())

    def _convert_features(self, features: Any) -> dict[str, Any]:
        """Convert features to dictionary format.

        Args:
            features: Input features.

        Returns:
            Dictionary of features.
        """
        if isinstance(features, dict):
            return {k: self._convert_value(v) for k, v in features.items()}

        # Array-like
        try:
            arr = np.atleast_1d(features).flatten()
            if self.feature_names:
                return {
                    name: self._convert_value(arr[i]) if i < len(arr) else None
                    for i, name in enumerate(self.feature_names)
                }
            return {
                f"feature_{i}": self._convert_value(v)
                for i, v in enumerate(arr)
            }
        except Exception:
            return {"input": features}

    def _convert_value(self, value: Any) -> Any:
        """Convert value to JSON-serializable format.

        Args:
            value: Value to convert.

        Returns:
            JSON-serializable value.
        """
        if isinstance(value, np.ndarray):
            return value.tolist()
        if isinstance(value, (np.integer, np.floating)):
            return value.item()
        return value

    def _flush_buffer(self) -> None:
        """Send buffered predictions to Sentinel."""
        if not self._buffer or not self.sentinel_client:
            return

        try:
            self.sentinel_client.log_predictions_batch(self._buffer)
        except Exception as e:
            logger.error(f"Failed to send predictions to Sentinel: {e}")

        self._buffer = []

    def flush(self) -> None:
        """Manually flush buffer."""
        self._flush_buffer()

    def wrap(self, model: Any) -> "MLflowModelWrapper":
        """Wrap an MLflow model for automatic monitoring.

        Args:
            model: MLflow pyfunc model.

        Returns:
            Wrapped model with monitoring.
        """
        return MLflowModelWrapper(model, self)

    def get_stats(self) -> dict[str, Any]:
        """Get monitoring statistics.

        Returns:
            Statistics dictionary.
        """
        return {
            "mlflow_model_name": self.mlflow_model_name,
            "sentinel_model_id": self.sentinel_model_id,
            "total_predictions": self._prediction_count,
            "tracked_predictions": self._tracked_count,
            "sample_rate": self.sample_rate,
            "buffer_size": len(self._buffer),
        }


class MLflowModelWrapper:
    """Wrapper for MLflow pyfunc models with automatic monitoring.

    Wraps an MLflow pyfunc model to automatically track predictions
    through the Sentinel monitor.

    Example:
        ```python
        model = mlflow.pyfunc.load_model("models:/my-model/Production")
        monitor = MLflowModelMonitor("my-model", sentinel_client)
        wrapped = MLflowModelWrapper(model, monitor)

        # Predictions are automatically tracked
        predictions = wrapped.predict(X_test)
        ```
    """

    def __init__(
        self,
        model: Any,
        monitor: MLflowModelMonitor,
    ) -> None:
        """Initialize wrapper.

        Args:
            model: MLflow pyfunc model.
            monitor: Sentinel monitor.
        """
        self._model = model
        self._monitor = monitor

    def predict(
        self,
        data: Any,
        params: dict[str, Any] | None = None,
    ) -> Any:
        """Make prediction and track.

        Args:
            data: Input data (DataFrame or array-like).
            params: Optional prediction parameters.

        Returns:
            Model predictions.
        """
        # Make prediction
        if params:
            predictions = self._model.predict(data, params=params)
        else:
            predictions = self._model.predict(data)

        # Track predictions
        self._track_batch(data, predictions)

        return predictions

    def _track_batch(self, data: Any, predictions: Any) -> None:
        """Track batch predictions.

        Args:
            data: Input data.
            predictions: Predictions.
        """
        try:
            # Handle pandas DataFrame
            if hasattr(data, "iterrows"):
                for (_, row), pred in zip(data.iterrows(), np.atleast_1d(predictions)):
                    self._monitor.track_prediction(row.to_dict(), pred)
            # Handle numpy array
            elif hasattr(data, "__iter__"):
                data_arr = np.atleast_2d(data)
                pred_arr = np.atleast_1d(predictions)
                for i, row in enumerate(data_arr):
                    pred = pred_arr[i] if i < len(pred_arr) else pred_arr[0]
                    self._monitor.track_prediction(row, pred)
            else:
                self._monitor.track_prediction(data, predictions)
        except Exception as e:
            logger.error(f"Failed to track predictions: {e}")

    def __getattr__(self, name: str) -> Any:
        """Delegate to wrapped model.

        Args:
            name: Attribute name.

        Returns:
            Attribute from wrapped model.
        """
        return getattr(self._model, name)


class SentinelMLflowCallback:
    """MLflow training callback for Sentinel integration.

    Automatically sets up reference data and model registration
    during MLflow training runs.

    Example:
        ```python
        from sentinel.integrations.mlflow import SentinelMLflowCallback

        callback = SentinelMLflowCallback(
            sentinel_client=client,
            model_name="my-classifier",
        )

        with mlflow.start_run():
            model.fit(X_train, y_train)
            callback.on_training_end(X_train, y_train, model)
        ```
    """

    def __init__(
        self,
        sentinel_client: Any,
        model_name: str,
        auto_set_reference: bool = True,
        auto_register: bool = True,
        feature_names: list[str] | None = None,
    ) -> None:
        """Initialize callback.

        Args:
            sentinel_client: Sentinel SDK client.
            model_name: Name for the Sentinel model.
            auto_set_reference: Whether to auto-set reference data.
            auto_register: Whether to auto-register the model.
            feature_names: Optional feature names.
        """
        self.sentinel_client = sentinel_client
        self.model_name = model_name
        self.auto_set_reference = auto_set_reference
        self.auto_register = auto_register
        self.feature_names = feature_names

        self._sentinel_model_id: str | None = None

    def on_training_start(
        self,
        X_train: Any,
        y_train: Any | None = None,
    ) -> None:
        """Called at training start.

        Args:
            X_train: Training features.
            y_train: Training labels.
        """
        if self.auto_register:
            self._register_model(X_train)

    def on_training_end(
        self,
        X_train: Any,
        y_train: Any | None = None,
        model: Any = None,
    ) -> None:
        """Called at training end.

        Args:
            X_train: Training features.
            y_train: Training labels.
            model: Trained model.
        """
        # Register model if not already done
        if not self._sentinel_model_id and self.auto_register:
            self._register_model(X_train)

        # Set reference data
        if self.auto_set_reference and self._sentinel_model_id:
            self._set_reference_data(X_train, y_train)

    def _register_model(self, X_train: Any) -> None:
        """Register model in Sentinel.

        Args:
            X_train: Training features for feature inference.
        """
        from sentinel.core.models import Feature
        from sentinel.core.types import DataType

        # Infer features
        features = []
        if hasattr(X_train, "columns"):
            # DataFrame
            for col in X_train.columns:
                dtype = X_train[col].dtype
                data_type = DataType.NUMERIC if np.issubdtype(dtype, np.number) else DataType.CATEGORICAL
                features.append(Feature(name=col, data_type=data_type))
        elif self.feature_names:
            for name in self.feature_names:
                features.append(Feature(name=name, data_type=DataType.UNKNOWN))
        else:
            # Infer from shape
            n_features = X_train.shape[1] if hasattr(X_train, "shape") and len(X_train.shape) > 1 else 1
            for i in range(n_features):
                features.append(Feature(name=f"feature_{i}", data_type=DataType.NUMERIC))

        try:
            model = self.sentinel_client.register_model(
                name=self.model_name,
                features=features,
                prediction_type="classification",
                metadata={"source": "mlflow_callback"},
            )
            self._sentinel_model_id = model.id
            logger.info(f"Registered model {self.model_name} in Sentinel")
        except Exception as e:
            logger.error(f"Failed to register model: {e}")

    def _set_reference_data(
        self,
        X_train: Any,
        y_train: Any | None,
    ) -> None:
        """Set reference data in Sentinel.

        Args:
            X_train: Training features.
            y_train: Training labels.
        """
        if not self._sentinel_model_id:
            return

        try:
            # Calculate feature statistics
            feature_stats: dict[str, dict[str, Any]] = {}

            if hasattr(X_train, "columns"):
                # DataFrame
                for col in X_train.columns:
                    values = X_train[col].values
                    if np.issubdtype(values.dtype, np.number):
                        feature_stats[col] = {
                            "type": "numeric",
                            "mean": float(np.mean(values)),
                            "std": float(np.std(values)),
                            "min": float(np.min(values)),
                            "max": float(np.max(values)),
                            "n_samples": len(values),
                        }
                    else:
                        unique, counts = np.unique(values, return_counts=True)
                        distribution = {str(u): int(c) / len(values) for u, c in zip(unique, counts)}
                        feature_stats[col] = {
                            "type": "categorical",
                            "distribution": distribution,
                            "n_samples": len(values),
                        }
            else:
                # Array
                X_arr = np.atleast_2d(X_train)
                names = self.feature_names or [f"feature_{i}" for i in range(X_arr.shape[1])]
                for i, name in enumerate(names):
                    if i < X_arr.shape[1]:
                        values = X_arr[:, i]
                        feature_stats[name] = {
                            "type": "numeric",
                            "mean": float(np.mean(values)),
                            "std": float(np.std(values)),
                            "min": float(np.min(values)),
                            "max": float(np.max(values)),
                            "n_samples": len(values),
                        }

            n_samples = len(X_train) if hasattr(X_train, "__len__") else 1

            self.sentinel_client.set_reference_data(
                model_id=self._sentinel_model_id,
                feature_statistics=feature_stats,
                n_samples=n_samples,
            )
            logger.info(f"Set reference data for model {self.model_name}")

        except Exception as e:
            logger.error(f"Failed to set reference data: {e}")

    @property
    def model_id(self) -> str | None:
        """Get the Sentinel model ID."""
        return self._sentinel_model_id


def load_monitored_model(
    model_uri: str,
    sentinel_client: Any,
    sample_rate: float = 1.0,
) -> MLflowModelWrapper:
    """Load an MLflow model with Sentinel monitoring.

    Convenience function to load and wrap an MLflow model.

    Args:
        model_uri: MLflow model URI (e.g., "models:/my-model/Production").
        sentinel_client: Sentinel SDK client.
        sample_rate: Fraction of predictions to track.

    Returns:
        Wrapped model with monitoring.

    Example:
        ```python
        from sentinel.integrations.mlflow import load_monitored_model

        model = load_monitored_model(
            "models:/fraud-detector/Production",
            sentinel_client,
        )
        predictions = model.predict(X)  # Automatically tracked
        ```
    """
    try:
        import mlflow
    except ImportError as e:
        raise ImportError(
            "MLflow is required for this function. "
            "Install with: pip install mlflow"
        ) from e

    # Load model
    model = mlflow.pyfunc.load_model(model_uri)

    # Extract model name from URI
    # URI format: models:/model-name/version or models:/model-name/stage
    parts = model_uri.split("/")
    model_name = parts[1] if len(parts) > 1 else "unknown"

    # Create monitor and wrapper
    monitor = MLflowModelMonitor(
        mlflow_model_name=model_name,
        sentinel_client=sentinel_client,
        sample_rate=sample_rate,
    )

    return MLflowModelWrapper(model, monitor)

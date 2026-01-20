"""Decorators for automatic prediction monitoring."""

import functools
import logging
from datetime import datetime
from typing import Any, Callable, TypeVar, ParamSpec

from sentinel.sdk.client import SentinelClient

logger = logging.getLogger(__name__)

P = ParamSpec("P")
R = TypeVar("R")

# Global client instance for decorator
_global_client: SentinelClient | None = None


def set_global_client(client: SentinelClient) -> None:
    """Set the global client for decorators.

    Args:
        client: SentinelClient instance to use.
    """
    global _global_client
    _global_client = client


def get_global_client() -> SentinelClient | None:
    """Get the global client.

    Returns:
        Global SentinelClient or None.
    """
    return _global_client


def monitor_prediction(
    model_id: str | None = None,
    model_name: str | None = None,
    client: SentinelClient | None = None,
    feature_extractor: Callable[..., dict[str, Any]] | None = None,
    proba_extractor: Callable[[Any], list[float] | None] | None = None,
    log_errors: bool = True,
    async_logging: bool = False,
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Decorator for automatic prediction logging.

    This decorator wraps a prediction function and automatically logs
    predictions to Sentinel.

    Args:
        model_id: Model identifier (required if model_name not provided).
        model_name: Model name to look up (alternative to model_id).
        client: SentinelClient to use (uses global if not provided).
        feature_extractor: Function to extract features from args/kwargs.
        proba_extractor: Function to extract probabilities from prediction.
        log_errors: Whether to log errors or raise them.
        async_logging: Whether to log asynchronously (not implemented yet).

    Returns:
        Decorated function.

    Example:
        ```python
        from sentinel.sdk import SentinelClient, monitor_prediction, set_global_client

        # Set up client
        set_global_client(SentinelClient("http://localhost:8000"))

        # Define feature extractor
        def extract_features(X, **kwargs):
            return {"feature1": X[0], "feature2": X[1]}

        @monitor_prediction(
            model_id="my-model-id",
            feature_extractor=extract_features,
        )
        def predict(X):
            return model.predict(X)
        ```
    """

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        # Resolve model_id once at decoration time if using model_name
        _resolved_model_id: str | None = model_id
        _resolved = False

        @functools.wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            nonlocal _resolved_model_id, _resolved

            # Get client
            active_client = client or _global_client
            if active_client is None:
                if log_errors:
                    logger.warning(
                        "No Sentinel client configured. Skipping prediction logging."
                    )
                return func(*args, **kwargs)

            # Resolve model_id from model_name if needed
            if not _resolved and model_name and not _resolved_model_id:
                try:
                    model = active_client.get_model_by_name(model_name)
                    if model:
                        _resolved_model_id = model.id
                    else:
                        logger.warning(f"Model not found: {model_name}")
                except Exception as e:
                    if log_errors:
                        logger.warning(f"Failed to resolve model: {e}")
                _resolved = True

            if not _resolved_model_id:
                if log_errors:
                    logger.warning("No model_id available. Skipping prediction logging.")
                return func(*args, **kwargs)

            # Extract features
            features: dict[str, Any] = {}
            if feature_extractor:
                try:
                    features = feature_extractor(*args, **kwargs)
                except Exception as e:
                    if log_errors:
                        logger.warning(f"Feature extraction failed: {e}")
                    features = {}
            else:
                # Default: try to use first positional arg as features
                if args and isinstance(args[0], dict):
                    features = args[0]

            # Call the actual function
            prediction = func(*args, **kwargs)

            # Extract probabilities
            probas: list[float] | None = None
            if proba_extractor:
                try:
                    probas = proba_extractor(prediction)
                except Exception as e:
                    if log_errors:
                        logger.warning(f"Probability extraction failed: {e}")

            # Log prediction
            try:
                active_client.log_prediction(
                    model_id=_resolved_model_id,
                    features=features,
                    prediction=prediction,
                    prediction_proba=probas,
                    timestamp=datetime.utcnow(),
                )
            except Exception as e:
                if log_errors:
                    logger.warning(f"Failed to log prediction: {e}")
                else:
                    raise

            return prediction

        return wrapper

    return decorator


class MonitoredModel:
    """Wrapper class for monitoring model predictions.

    Provides a cleaner interface for wrapping existing models.

    Example:
        ```python
        from sentinel.sdk import SentinelClient, MonitoredModel

        client = SentinelClient("http://localhost:8000")
        model = MyModel()

        monitored = MonitoredModel(
            model=model,
            model_id="my-model-id",
            client=client,
            predict_method="predict",
        )

        # Now predictions are automatically logged
        result = monitored.predict(X)
        ```
    """

    def __init__(
        self,
        model: Any,
        model_id: str,
        client: SentinelClient,
        predict_method: str = "predict",
        proba_method: str | None = "predict_proba",
        feature_names: list[str] | None = None,
    ) -> None:
        """Initialize monitored model.

        Args:
            model: The model to wrap.
            model_id: Sentinel model ID.
            client: SentinelClient for logging.
            predict_method: Name of prediction method.
            proba_method: Name of probability method (optional).
            feature_names: Feature names for logging.
        """
        self._model = model
        self._model_id = model_id
        self._client = client
        self._predict_method = predict_method
        self._proba_method = proba_method
        self._feature_names = feature_names

    def __getattr__(self, name: str) -> Any:
        """Proxy attribute access to underlying model."""
        return getattr(self._model, name)

    def predict(self, X: Any, **kwargs: Any) -> Any:
        """Make a prediction and log it.

        Args:
            X: Input features.
            **kwargs: Additional arguments for predict.

        Returns:
            Model prediction.
        """
        # Get prediction
        predict_fn = getattr(self._model, self._predict_method)
        prediction = predict_fn(X, **kwargs)

        # Get probabilities if available
        probas = None
        if self._proba_method and hasattr(self._model, self._proba_method):
            try:
                proba_fn = getattr(self._model, self._proba_method)
                proba_result = proba_fn(X, **kwargs)
                if hasattr(proba_result, "tolist"):
                    probas = proba_result[0].tolist()
            except Exception:
                pass

        # Extract features
        features = self._extract_features(X)

        # Log prediction
        try:
            pred_value = prediction
            if hasattr(prediction, "tolist"):
                pred_value = prediction[0] if len(prediction) == 1 else prediction.tolist()

            self._client.log_prediction(
                model_id=self._model_id,
                features=features,
                prediction=pred_value,
                prediction_proba=probas,
            )
        except Exception as e:
            logger.warning(f"Failed to log prediction: {e}")

        return prediction

    def _extract_features(self, X: Any) -> dict[str, Any]:
        """Extract feature dict from input."""
        if isinstance(X, dict):
            return X

        # Try to convert array-like to dict
        try:
            import numpy as np

            if isinstance(X, np.ndarray):
                X = X.flatten()
                if self._feature_names and len(self._feature_names) == len(X):
                    return dict(zip(self._feature_names, X.tolist()))
                return {f"feature_{i}": v for i, v in enumerate(X.tolist())}
        except ImportError:
            pass

        # Try pandas DataFrame
        try:
            import pandas as pd

            if isinstance(X, pd.DataFrame):
                return X.iloc[0].to_dict()
        except ImportError:
            pass

        return {"input": str(X)}

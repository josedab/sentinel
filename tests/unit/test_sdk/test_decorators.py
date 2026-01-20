"""Tests for SDK decorators."""

from datetime import datetime
from typing import Any
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from sentinel.sdk.decorators import (
    MonitoredModel,
    get_global_client,
    monitor_prediction,
    set_global_client,
)


class TestGlobalClient:
    """Tests for global client management."""

    def test_set_and_get_global_client(self) -> None:
        """Test setting and getting the global client."""
        mock_client = MagicMock()

        set_global_client(mock_client)
        retrieved = get_global_client()

        assert retrieved is mock_client

        # Clean up
        set_global_client(None)  # type: ignore

    def test_get_global_client_when_not_set(self) -> None:
        """Test getting global client when none is set."""
        set_global_client(None)  # type: ignore

        result = get_global_client()

        assert result is None


class TestMonitorPrediction:
    """Tests for monitor_prediction decorator."""

    def setup_method(self) -> None:
        """Reset global client before each test."""
        set_global_client(None)  # type: ignore

    def test_decorator_without_client(self) -> None:
        """Test decorator behavior when no client is configured."""

        @monitor_prediction(model_id="test-model")
        def predict(x: int) -> int:
            return x * 2

        result = predict(5)

        assert result == 10

    def test_decorator_with_client(self) -> None:
        """Test decorator logs prediction when client is configured."""
        mock_client = MagicMock()
        set_global_client(mock_client)

        @monitor_prediction(model_id="test-model")
        def predict(features: dict) -> int:
            return 1

        result = predict({"feature1": 1.0, "feature2": 2.0})

        assert result == 1
        mock_client.log_prediction.assert_called_once()
        call_kwargs = mock_client.log_prediction.call_args[1]
        assert call_kwargs["model_id"] == "test-model"
        assert call_kwargs["prediction"] == 1

    def test_decorator_with_explicit_client(self) -> None:
        """Test decorator with explicitly passed client."""
        mock_client = MagicMock()

        @monitor_prediction(model_id="test-model", client=mock_client)
        def predict(x: int) -> int:
            return x * 2

        result = predict(5)

        assert result == 10
        mock_client.log_prediction.assert_called_once()

    def test_decorator_with_feature_extractor(self) -> None:
        """Test decorator with custom feature extractor."""
        mock_client = MagicMock()
        set_global_client(mock_client)

        def extract_features(x: list, **kwargs: Any) -> dict:
            return {"f1": x[0], "f2": x[1]}

        @monitor_prediction(
            model_id="test-model",
            feature_extractor=extract_features,
        )
        def predict(x: list) -> int:
            return sum(x)

        result = predict([1, 2, 3])

        assert result == 6
        call_kwargs = mock_client.log_prediction.call_args[1]
        assert call_kwargs["features"] == {"f1": 1, "f2": 2}

    def test_decorator_with_proba_extractor(self) -> None:
        """Test decorator with probability extractor."""
        mock_client = MagicMock()
        set_global_client(mock_client)

        def extract_proba(pred: dict) -> list:
            return pred["probabilities"]

        @monitor_prediction(
            model_id="test-model",
            proba_extractor=extract_proba,
        )
        def predict(x: int) -> dict:
            return {"class": 1, "probabilities": [0.3, 0.7]}

        result = predict(5)

        assert result == {"class": 1, "probabilities": [0.3, 0.7]}
        call_kwargs = mock_client.log_prediction.call_args[1]
        assert call_kwargs["prediction_proba"] == [0.3, 0.7]

    def test_decorator_with_model_name(self) -> None:
        """Test decorator resolving model_id from model_name."""
        mock_client = MagicMock()
        mock_model = MagicMock()
        mock_model.id = "resolved-model-id"
        mock_client.get_model_by_name.return_value = mock_model
        set_global_client(mock_client)

        @monitor_prediction(model_name="my-model")
        def predict(x: int) -> int:
            return x

        result = predict(5)

        assert result == 5
        mock_client.get_model_by_name.assert_called_once_with("my-model")
        call_kwargs = mock_client.log_prediction.call_args[1]
        assert call_kwargs["model_id"] == "resolved-model-id"

    def test_decorator_model_name_not_found(self) -> None:
        """Test decorator when model_name cannot be resolved."""
        mock_client = MagicMock()
        mock_client.get_model_by_name.return_value = None
        set_global_client(mock_client)

        @monitor_prediction(model_name="nonexistent-model")
        def predict(x: int) -> int:
            return x

        result = predict(5)

        # Should still return result, just not log
        assert result == 5
        mock_client.log_prediction.assert_not_called()

    def test_decorator_log_errors_false(self) -> None:
        """Test decorator raises errors when log_errors=False."""
        mock_client = MagicMock()
        mock_client.log_prediction.side_effect = Exception("API Error")
        set_global_client(mock_client)

        @monitor_prediction(model_id="test-model", log_errors=False)
        def predict(x: int) -> int:
            return x

        with pytest.raises(Exception, match="API Error"):
            predict(5)

    def test_decorator_log_errors_true(self) -> None:
        """Test decorator suppresses errors when log_errors=True."""
        mock_client = MagicMock()
        mock_client.log_prediction.side_effect = Exception("API Error")
        set_global_client(mock_client)

        @monitor_prediction(model_id="test-model", log_errors=True)
        def predict(x: int) -> int:
            return x

        result = predict(5)

        assert result == 5  # Should not raise

    def test_decorator_feature_extractor_failure(self) -> None:
        """Test decorator handles feature extractor failure."""
        mock_client = MagicMock()
        set_global_client(mock_client)

        def bad_extractor(*args: Any, **kwargs: Any) -> dict:
            raise ValueError("Extraction failed")

        @monitor_prediction(
            model_id="test-model",
            feature_extractor=bad_extractor,
            log_errors=True,
        )
        def predict(x: int) -> int:
            return x

        result = predict(5)

        assert result == 5
        # Should still log but with empty features
        mock_client.log_prediction.assert_called_once()
        call_kwargs = mock_client.log_prediction.call_args[1]
        assert call_kwargs["features"] == {}

    def test_decorator_uses_dict_first_arg_as_features(self) -> None:
        """Test decorator uses first dict arg as features if no extractor."""
        mock_client = MagicMock()
        set_global_client(mock_client)

        @monitor_prediction(model_id="test-model")
        def predict(features: dict) -> int:
            return 1

        predict({"a": 1, "b": 2})

        call_kwargs = mock_client.log_prediction.call_args[1]
        assert call_kwargs["features"] == {"a": 1, "b": 2}


class TestMonitoredModel:
    """Tests for MonitoredModel wrapper class."""

    def test_init(self) -> None:
        """Test MonitoredModel initialization."""
        mock_model = MagicMock()
        mock_client = MagicMock()

        monitored = MonitoredModel(
            model=mock_model,
            model_id="test-id",
            client=mock_client,
            predict_method="predict",
            proba_method="predict_proba",
            feature_names=["f1", "f2"],
        )

        assert monitored._model is mock_model
        assert monitored._model_id == "test-id"
        assert monitored._client is mock_client
        assert monitored._feature_names == ["f1", "f2"]

    def test_predict_logs_prediction(self) -> None:
        """Test that predict logs to the client."""
        mock_model = MagicMock()
        mock_model.predict.return_value = np.array([1])
        mock_client = MagicMock()

        monitored = MonitoredModel(
            model=mock_model,
            model_id="test-id",
            client=mock_client,
            proba_method=None,
        )

        result = monitored.predict({"a": 1, "b": 2})

        assert np.array_equal(result, np.array([1]))
        mock_client.log_prediction.assert_called_once()

    def test_predict_with_probabilities(self) -> None:
        """Test prediction logging with probabilities."""
        mock_model = MagicMock()
        mock_model.predict.return_value = np.array([1])
        mock_model.predict_proba.return_value = np.array([[0.3, 0.7]])
        mock_client = MagicMock()

        monitored = MonitoredModel(
            model=mock_model,
            model_id="test-id",
            client=mock_client,
        )

        monitored.predict({"a": 1})

        call_kwargs = mock_client.log_prediction.call_args[1]
        assert call_kwargs["prediction_proba"] == [0.3, 0.7]

    def test_predict_handles_logging_error(self) -> None:
        """Test that predict handles logging errors gracefully."""
        mock_model = MagicMock()
        mock_model.predict.return_value = np.array([1])
        mock_client = MagicMock()
        mock_client.log_prediction.side_effect = Exception("API Error")

        monitored = MonitoredModel(
            model=mock_model,
            model_id="test-id",
            client=mock_client,
            proba_method=None,
        )

        # Should not raise
        result = monitored.predict({"a": 1})

        assert np.array_equal(result, np.array([1]))

    def test_getattr_proxies_to_model(self) -> None:
        """Test that attribute access is proxied to underlying model."""
        mock_model = MagicMock()
        mock_model.some_attribute = "value"
        mock_client = MagicMock()

        monitored = MonitoredModel(
            model=mock_model,
            model_id="test-id",
            client=mock_client,
        )

        assert monitored.some_attribute == "value"

    def test_extract_features_from_dict(self) -> None:
        """Test feature extraction from dict input."""
        mock_model = MagicMock()
        mock_client = MagicMock()

        monitored = MonitoredModel(
            model=mock_model,
            model_id="test-id",
            client=mock_client,
        )

        features = monitored._extract_features({"a": 1, "b": 2})

        assert features == {"a": 1, "b": 2}

    def test_extract_features_from_numpy_array(self) -> None:
        """Test feature extraction from numpy array."""
        mock_model = MagicMock()
        mock_client = MagicMock()

        monitored = MonitoredModel(
            model=mock_model,
            model_id="test-id",
            client=mock_client,
            feature_names=["f1", "f2"],
        )

        features = monitored._extract_features(np.array([1.0, 2.0]))

        assert features == {"f1": 1.0, "f2": 2.0}

    def test_extract_features_from_numpy_without_names(self) -> None:
        """Test feature extraction from numpy without feature names."""
        mock_model = MagicMock()
        mock_client = MagicMock()

        monitored = MonitoredModel(
            model=mock_model,
            model_id="test-id",
            client=mock_client,
        )

        features = monitored._extract_features(np.array([1.0, 2.0]))

        assert features == {"feature_0": 1.0, "feature_1": 2.0}

    def test_extract_features_fallback(self) -> None:
        """Test feature extraction fallback for unknown types."""
        mock_model = MagicMock()
        mock_client = MagicMock()

        monitored = MonitoredModel(
            model=mock_model,
            model_id="test-id",
            client=mock_client,
        )

        features = monitored._extract_features("unknown input")

        assert "input" in features
        assert features["input"] == "unknown input"

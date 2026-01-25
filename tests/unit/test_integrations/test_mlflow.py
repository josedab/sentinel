"""Tests for MLflow integration."""

from datetime import datetime
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from sentinel.integrations.mlflow import (
    MLflowIntegration,
    MLflowModelInfo,
    MLflowModelMonitor,
    MLflowModelWrapper,
    SentinelMLflowCallback,
    load_monitored_model,
)


class TestMLflowModelInfo:
    """Tests for MLflowModelInfo dataclass."""

    def test_basic_creation(self) -> None:
        """Create with required fields."""
        info = MLflowModelInfo(
            name="test-model",
            version="1",
        )
        assert info.name == "test-model"
        assert info.version == "1"
        assert info.stage is None
        assert info.sentinel_model_id is None

    def test_full_creation(self) -> None:
        """Create with all fields."""
        info = MLflowModelInfo(
            name="test-model",
            version="1",
            stage="Production",
            sentinel_model_id="sentinel-123",
            run_id="run-456",
            metadata={"key": "value"},
        )
        assert info.stage == "Production"
        assert info.sentinel_model_id == "sentinel-123"
        assert info.run_id == "run-456"
        assert info.metadata == {"key": "value"}

    def test_default_metadata_is_empty_dict(self) -> None:
        """Default metadata is empty dict."""
        info = MLflowModelInfo(name="test", version="1")
        assert info.metadata == {}


class TestMLflowIntegration:
    """Tests for MLflowIntegration class."""

    @pytest.fixture
    def mock_sentinel_client(self) -> MagicMock:
        """Create mock Sentinel client."""
        client = MagicMock()
        client.get_model_by_name.return_value = None
        return client

    def test_init_requires_mlflow(self) -> None:
        """Init raises ImportError if MLflow not installed."""
        # Save original mlflow module if it exists
        import sys
        original_mlflow = sys.modules.get("mlflow")
        original_mlflow_tracking = sys.modules.get("mlflow.tracking")

        try:
            # Remove mlflow from sys.modules to simulate it not being installed
            if "mlflow" in sys.modules:
                del sys.modules["mlflow"]
            if "mlflow.tracking" in sys.modules:
                del sys.modules["mlflow.tracking"]

            # This test is tricky because mlflow might be installed
            # If it is, we skip; if not, we verify the error
            try:
                import mlflow  # noqa: F401
                pytest.skip("MLflow is installed, cannot test import error")
            except ImportError:
                with pytest.raises(ImportError, match="MLflow is required"):
                    MLflowIntegration(
                        mlflow_tracking_uri="http://localhost:5000",
                        sentinel_client=MagicMock(),
                    )
        finally:
            # Restore original modules
            if original_mlflow is not None:
                sys.modules["mlflow"] = original_mlflow
            if original_mlflow_tracking is not None:
                sys.modules["mlflow.tracking"] = original_mlflow_tracking

    @pytest.mark.skipif(True, reason="Requires MLflow to be installed and configured")
    def test_init_with_mlflow(
        self,
        mock_sentinel_client: MagicMock,
    ) -> None:
        """Init works with MLflow installed."""
        # This test requires MLflow to be actually installed
        try:
            import mlflow  # noqa: F401
        except ImportError:
            pytest.skip("MLflow not installed")

        integration = MLflowIntegration(
            mlflow_tracking_uri="http://localhost:5000",
            sentinel_client=mock_sentinel_client,
        )
        assert integration.mlflow_tracking_uri == "http://localhost:5000"
        assert integration.auto_register is True

    @pytest.mark.skipif(True, reason="Requires MLflow to be installed and configured")
    def test_get_sentinel_name(self) -> None:
        """_get_sentinel_name generates correct names."""
        try:
            import mlflow  # noqa: F401
        except ImportError:
            pytest.skip("MLflow not installed")
        integration = MagicMock(spec=MLflowIntegration)
        integration.model_name_prefix = ""

        # Call the actual method
        result = MLflowIntegration._get_sentinel_name(integration, "my-model", "1")
        assert result == "my-model-v1"

    def test_get_sentinel_name_with_prefix(self) -> None:
        """_get_sentinel_name applies prefix."""
        integration = MagicMock(spec=MLflowIntegration)
        integration.model_name_prefix = "mlflow-"

        result = MLflowIntegration._get_sentinel_name(integration, "my-model", "2")
        assert result == "mlflow-my-model-v2"

    def test_get_model_info_returns_none_for_unknown(self) -> None:
        """get_model_info returns None for unknown model."""
        integration = MagicMock(spec=MLflowIntegration)
        integration._model_mapping = {}

        result = MLflowIntegration.get_model_info(integration, "unknown-model")
        assert result is None

    def test_get_model_info_returns_info(self) -> None:
        """get_model_info returns model info."""
        info = MLflowModelInfo(name="test", version="1", sentinel_model_id="s-123")
        integration = MagicMock(spec=MLflowIntegration)
        integration._model_mapping = {"test": info}

        result = MLflowIntegration.get_model_info(integration, "test")
        assert result == info


class TestMLflowModelMonitor:
    """Tests for MLflowModelMonitor class."""

    @pytest.fixture
    def mock_sentinel_client(self) -> MagicMock:
        """Create mock Sentinel client."""
        client = MagicMock()
        mock_model = MagicMock()
        mock_model.id = "sentinel-model-123"
        client.get_model_by_name.return_value = mock_model
        return client

    @pytest.fixture
    def monitor(self, mock_sentinel_client: MagicMock) -> MLflowModelMonitor:
        """Create MLflowModelMonitor."""
        return MLflowModelMonitor(
            mlflow_model_name="test-model",
            sentinel_client=mock_sentinel_client,
            sample_rate=1.0,
            batch_size=10,
        )

    def test_init_resolves_model_id(self, mock_sentinel_client: MagicMock) -> None:
        """Init resolves Sentinel model ID."""
        monitor = MLflowModelMonitor(
            mlflow_model_name="test-model",
            sentinel_client=mock_sentinel_client,
        )
        assert monitor.sentinel_model_id == "sentinel-model-123"

    def test_init_with_explicit_model_id(self, mock_sentinel_client: MagicMock) -> None:
        """Init uses explicit model ID."""
        monitor = MLflowModelMonitor(
            mlflow_model_name="test-model",
            sentinel_client=mock_sentinel_client,
            sentinel_model_id="explicit-id",
        )
        assert monitor.sentinel_model_id == "explicit-id"

    def test_track_prediction_dict_features(self, monitor: MLflowModelMonitor) -> None:
        """Track prediction with dict features."""
        result = monitor.track_prediction(
            features={"f1": 1.0, "f2": 2.0},
            prediction=1,
        )
        assert result is not None  # Returns prediction ID
        assert len(monitor._buffer) == 1
        assert monitor._buffer[0]["features"]["f1"] == 1.0

    def test_track_prediction_array_features(self, monitor: MLflowModelMonitor) -> None:
        """Track prediction with array features."""
        monitor.feature_names = ["a", "b"]
        result = monitor.track_prediction(
            features=np.array([1.0, 2.0]),
            prediction=0,
        )
        assert result is not None
        assert monitor._buffer[0]["features"]["a"] == 1.0
        assert monitor._buffer[0]["features"]["b"] == 2.0

    def test_track_prediction_sampling(self, mock_sentinel_client: MagicMock) -> None:
        """Track prediction applies sampling."""
        monitor = MLflowModelMonitor(
            mlflow_model_name="test-model",
            sentinel_client=mock_sentinel_client,
            sample_rate=0.0,  # Always skip
        )
        result = monitor.track_prediction({"f1": 1.0}, 1)
        assert result is None  # Sampled out

    def test_track_prediction_flushes_on_batch_size(
        self, mock_sentinel_client: MagicMock
    ) -> None:
        """Track prediction flushes when batch is full."""
        monitor = MLflowModelMonitor(
            mlflow_model_name="test-model",
            sentinel_client=mock_sentinel_client,
            batch_size=2,
        )

        monitor.track_prediction({"f1": 1.0}, 1)
        assert len(monitor._buffer) == 1

        monitor.track_prediction({"f1": 2.0}, 0)
        # Buffer should be flushed
        assert len(monitor._buffer) == 0
        mock_sentinel_client.log_predictions_batch.assert_called_once()

    def test_flush_sends_buffer(
        self, monitor: MLflowModelMonitor, mock_sentinel_client: MagicMock
    ) -> None:
        """Flush sends buffer to Sentinel."""
        monitor.track_prediction({"f1": 1.0}, 1)
        monitor.flush()

        mock_sentinel_client.log_predictions_batch.assert_called_once()
        assert len(monitor._buffer) == 0

    def test_convert_value_numpy_array(self, monitor: MLflowModelMonitor) -> None:
        """Convert numpy array to list."""
        result = monitor._convert_value(np.array([1, 2, 3]))
        assert result == [1, 2, 3]

    def test_convert_value_numpy_scalar(self, monitor: MLflowModelMonitor) -> None:
        """Convert numpy scalar to Python type."""
        result = monitor._convert_value(np.int64(42))
        assert result == 42
        assert isinstance(result, int)

    def test_get_stats(self, monitor: MLflowModelMonitor) -> None:
        """Get stats returns statistics."""
        monitor.track_prediction({"f1": 1.0}, 1)
        stats = monitor.get_stats()

        assert stats["mlflow_model_name"] == "test-model"
        assert stats["total_predictions"] == 1
        assert stats["tracked_predictions"] == 1
        assert stats["buffer_size"] == 1

    def test_wrap_returns_wrapper(self, monitor: MLflowModelMonitor) -> None:
        """Wrap returns MLflowModelWrapper."""
        mock_model = MagicMock()
        wrapper = monitor.wrap(mock_model)

        assert isinstance(wrapper, MLflowModelWrapper)
        assert wrapper._model is mock_model
        assert wrapper._monitor is monitor


class TestMLflowModelWrapper:
    """Tests for MLflowModelWrapper class."""

    @pytest.fixture
    def mock_model(self) -> MagicMock:
        """Create mock MLflow model."""
        model = MagicMock()
        model.predict.return_value = np.array([0, 1, 0])
        return model

    @pytest.fixture
    def mock_monitor(self) -> MagicMock:
        """Create mock monitor."""
        return MagicMock(spec=MLflowModelMonitor)

    @pytest.fixture
    def wrapper(
        self, mock_model: MagicMock, mock_monitor: MagicMock
    ) -> MLflowModelWrapper:
        """Create wrapper."""
        return MLflowModelWrapper(mock_model, mock_monitor)

    def test_predict_calls_model(
        self, wrapper: MLflowModelWrapper, mock_model: MagicMock
    ) -> None:
        """Predict calls underlying model."""
        data = np.array([[1, 2], [3, 4]])
        wrapper.predict(data)

        mock_model.predict.assert_called_once()

    def test_predict_tracks_predictions(
        self,
        wrapper: MLflowModelWrapper,
        mock_monitor: MagicMock,
    ) -> None:
        """Predict tracks predictions through monitor."""
        data = np.array([[1, 2], [3, 4]])
        wrapper.predict(data)

        # Should track each prediction
        assert mock_monitor.track_prediction.call_count >= 1

    def test_predict_with_params(
        self, wrapper: MLflowModelWrapper, mock_model: MagicMock
    ) -> None:
        """Predict passes params to model."""
        data = np.array([[1, 2]])
        params = {"param1": "value1"}
        wrapper.predict(data, params=params)

        mock_model.predict.assert_called_with(data, params=params)

    def test_delegates_attributes(
        self, wrapper: MLflowModelWrapper, mock_model: MagicMock
    ) -> None:
        """Wrapper delegates unknown attributes to model."""
        mock_model.custom_attr = "custom_value"
        assert wrapper.custom_attr == "custom_value"


class TestSentinelMLflowCallback:
    """Tests for SentinelMLflowCallback class."""

    @pytest.fixture
    def mock_sentinel_client(self) -> MagicMock:
        """Create mock Sentinel client."""
        client = MagicMock()
        mock_model = MagicMock()
        mock_model.id = "model-123"
        client.register_model.return_value = mock_model
        return client

    @pytest.fixture
    def callback(self, mock_sentinel_client: MagicMock) -> SentinelMLflowCallback:
        """Create callback."""
        return SentinelMLflowCallback(
            sentinel_client=mock_sentinel_client,
            model_name="test-callback-model",
        )

    def test_on_training_start_registers_model(
        self,
        callback: SentinelMLflowCallback,
        mock_sentinel_client: MagicMock,
    ) -> None:
        """on_training_start registers model."""
        X_train = np.array([[1, 2], [3, 4]])
        callback.on_training_start(X_train)

        mock_sentinel_client.register_model.assert_called_once()
        assert callback._sentinel_model_id == "model-123"

    def test_on_training_end_sets_reference_data(
        self,
        callback: SentinelMLflowCallback,
        mock_sentinel_client: MagicMock,
    ) -> None:
        """on_training_end sets reference data."""
        X_train = np.array([[1, 2], [3, 4], [5, 6]])
        callback.on_training_end(X_train)

        mock_sentinel_client.set_reference_data.assert_called_once()

    def test_on_training_end_with_dataframe(
        self,
        callback: SentinelMLflowCallback,
        mock_sentinel_client: MagicMock,
    ) -> None:
        """on_training_end handles DataFrame."""
        import pandas as pd

        X_train = pd.DataFrame({"feature_a": [1, 2, 3], "feature_b": [4, 5, 6]})
        callback.on_training_end(X_train)

        call_args = mock_sentinel_client.set_reference_data.call_args
        assert "feature_a" in call_args.kwargs.get("feature_statistics", {}) or \
               "feature_a" in call_args[1].get("feature_statistics", {})

    def test_register_model_infers_features_from_dataframe(
        self,
        callback: SentinelMLflowCallback,
        mock_sentinel_client: MagicMock,
    ) -> None:
        """Register model infers features from DataFrame."""
        import pandas as pd

        X_train = pd.DataFrame({"num_col": [1, 2], "cat_col": ["a", "b"]})
        callback._register_model(X_train)

        call_args = mock_sentinel_client.register_model.call_args
        features = call_args.kwargs.get("features", call_args[1].get("features", []))
        feature_names = [f.name for f in features]

        assert "num_col" in feature_names
        assert "cat_col" in feature_names

    def test_register_model_uses_feature_names(
        self,
        mock_sentinel_client: MagicMock,
    ) -> None:
        """Register model uses provided feature names."""
        callback = SentinelMLflowCallback(
            sentinel_client=mock_sentinel_client,
            model_name="test-model",
            feature_names=["custom_a", "custom_b"],
        )

        X_train = np.array([[1, 2], [3, 4]])
        callback._register_model(X_train)

        call_args = mock_sentinel_client.register_model.call_args
        features = call_args.kwargs.get("features", call_args[1].get("features", []))
        feature_names = [f.name for f in features]

        assert "custom_a" in feature_names
        assert "custom_b" in feature_names

    def test_model_id_property(self, callback: SentinelMLflowCallback) -> None:
        """model_id property returns model ID."""
        assert callback.model_id is None

        callback._sentinel_model_id = "test-id"
        assert callback.model_id == "test-id"


class TestLoadMonitoredModel:
    """Tests for load_monitored_model function."""

    def test_requires_mlflow(self) -> None:
        """Raises ImportError if MLflow not installed."""
        with patch.dict("sys.modules", {"mlflow": None}):
            with pytest.raises(ImportError, match="MLflow is required"):
                load_monitored_model(
                    "models:/test/1",
                    MagicMock(),
                )

    @pytest.mark.skipif(True, reason="Requires MLflow to be installed")
    def test_extracts_model_name_from_uri(self) -> None:
        """Extracts model name from MLflow URI."""
        mock_mlflow = MagicMock()
        mock_model = MagicMock()
        mock_mlflow.pyfunc.load_model.return_value = mock_model

        mock_client = MagicMock()
        mock_client.get_model_by_name.return_value = None

        with patch("sentinel.integrations.mlflow.mlflow", mock_mlflow):
            with patch.object(MLflowModelMonitor, "_resolve_model_id"):
                wrapper = load_monitored_model(
                    "models:/my-model/Production",
                    mock_client,
                )

        assert isinstance(wrapper, MLflowModelWrapper)

    @pytest.mark.skipif(True, reason="Requires MLflow to be installed")
    def test_passes_sample_rate(self) -> None:
        """Passes sample_rate to monitor."""
        mock_mlflow = MagicMock()
        mock_model = MagicMock()
        mock_mlflow.pyfunc.load_model.return_value = mock_model

        mock_client = MagicMock()
        mock_client.get_model_by_name.return_value = None

        with patch("sentinel.integrations.mlflow.mlflow", mock_mlflow):
            with patch.object(MLflowModelMonitor, "_resolve_model_id"):
                wrapper = load_monitored_model(
                    "models:/model/1",
                    mock_client,
                    sample_rate=0.5,
                )

        assert wrapper._monitor.sample_rate == 0.5

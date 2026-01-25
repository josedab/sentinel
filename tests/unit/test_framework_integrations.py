"""Tests for ML framework integrations."""

from datetime import datetime
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from sentinel.integrations.sklearn import (
    PredictionRecord,
    SklearnMonitor,
    SklearnModelWrapper,
    monitor_sklearn_model,
)
from sentinel.integrations.pytorch import (
    TrainingMetrics,
    InferenceRecord,
    PyTorchMonitor,
    InferenceContext,
    SentinelCallback,
    monitor_pytorch_model,
)
from sentinel.integrations.tensorflow import (
    EpochMetrics,
    TFPredictionRecord,
    TensorFlowMonitor,
    SentinelKerasCallback,
    MonitoredModel,
    monitor_tensorflow_model,
)


# ============================================================================
# Scikit-learn Integration Tests
# ============================================================================


class TestPredictionRecord:
    """Tests for PredictionRecord dataclass."""

    def test_creation(self) -> None:
        """Test record creation."""
        record = PredictionRecord(
            prediction_id="pred-123",
            model_id="model-1",
            features={"age": 25, "income": 50000},
            prediction=1,
        )

        assert record.prediction_id == "pred-123"
        assert record.features["age"] == 25


class TestSklearnMonitor:
    """Tests for SklearnMonitor."""

    @pytest.fixture
    def mock_client(self) -> MagicMock:
        """Create mock Sentinel client."""
        return MagicMock()

    @pytest.fixture
    def monitor(self, mock_client: MagicMock) -> SklearnMonitor:
        """Create monitor instance."""
        return SklearnMonitor(
            model_id="test-model",
            sentinel_client=mock_client,
            feature_names=["f1", "f2", "f3"],
            batch_size=5,
        )

    def test_track_prediction_single(self, monitor: SklearnMonitor) -> None:
        """Test tracking a single prediction."""
        X = np.array([1.0, 2.0, 3.0])
        prediction = 1

        record = monitor.track_prediction(X, prediction)

        assert record is not None
        assert record.model_id == "test-model"
        assert record.features["f1"] == 1.0

    def test_track_prediction_batch(self, monitor: SklearnMonitor) -> None:
        """Test tracking batch predictions."""
        X = np.array([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]])
        predictions = np.array([0, 1])

        monitor.track_prediction(X, predictions)

        assert len(monitor._buffer) == 2

    def test_sampling(self) -> None:
        """Test prediction sampling."""
        monitor = SklearnMonitor(
            model_id="test",
            sample_rate=0.0,  # Never sample
        )

        X = np.array([1.0, 2.0, 3.0])
        record = monitor.track_prediction(X, 1)

        assert record is None

    def test_flush_buffer(
        self,
        monitor: SklearnMonitor,
        mock_client: MagicMock,
    ) -> None:
        """Test buffer flushing."""
        X = np.array([1.0, 2.0, 3.0])

        # Fill buffer to trigger flush
        for i in range(5):
            monitor.track_prediction(X, i)

        mock_client.log_predictions.assert_called_once()

    def test_extract_features_with_names(self, monitor: SklearnMonitor) -> None:
        """Test feature extraction with names."""
        X = np.array([1.0, 2.0, 3.0])
        features = monitor._extract_features(X)

        assert features == {"f1": 1.0, "f2": 2.0, "f3": 3.0}

    def test_extract_features_without_names(self) -> None:
        """Test feature extraction without names."""
        monitor = SklearnMonitor(model_id="test")
        X = np.array([1.0, 2.0])
        features = monitor._extract_features(X)

        assert features == {"feature_0": 1.0, "feature_1": 2.0}

    def test_get_stats(self, monitor: SklearnMonitor) -> None:
        """Test getting statistics."""
        X = np.array([1.0, 2.0, 3.0])
        monitor.track_prediction(X, 1)
        monitor.track_prediction(X, 0)

        stats = monitor.get_stats()

        assert stats["total_predictions"] == 2
        assert stats["tracked_predictions"] == 2

    def test_set_reference_data(
        self,
        monitor: SklearnMonitor,
        mock_client: MagicMock,
    ) -> None:
        """Test setting reference data."""
        X = np.array([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]])
        y = np.array([0, 1])

        monitor.set_reference_data(X, y)

        mock_client.set_reference_data.assert_called_once()


class TestSklearnModelWrapper:
    """Tests for SklearnModelWrapper."""

    @pytest.fixture
    def mock_model(self) -> MagicMock:
        """Create mock sklearn model."""
        model = MagicMock()
        model.predict.return_value = np.array([1, 0, 1])
        model.predict_proba.return_value = np.array([
            [0.2, 0.8],
            [0.7, 0.3],
            [0.1, 0.9],
        ])
        return model

    @pytest.fixture
    def wrapper(self, mock_model: MagicMock) -> SklearnModelWrapper:
        """Create wrapper instance."""
        monitor = SklearnMonitor(model_id="test")
        return SklearnModelWrapper(mock_model, monitor)

    def test_predict(
        self,
        wrapper: SklearnModelWrapper,
        mock_model: MagicMock,
    ) -> None:
        """Test predict tracking."""
        X = np.array([[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]])

        result = wrapper.predict(X)

        mock_model.predict.assert_called_once()
        assert len(result) == 3

    def test_predict_proba(
        self,
        wrapper: SklearnModelWrapper,
        mock_model: MagicMock,
    ) -> None:
        """Test predict_proba tracking."""
        X = np.array([[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]])

        result = wrapper.predict_proba(X)

        mock_model.predict_proba.assert_called()
        assert result.shape == (3, 2)

    def test_fit_sets_reference(
        self,
        wrapper: SklearnModelWrapper,
        mock_model: MagicMock,
    ) -> None:
        """Test fit sets reference data."""
        X = np.array([[1.0, 2.0], [3.0, 4.0]])
        y = np.array([0, 1])

        wrapper.fit(X, y)

        mock_model.fit.assert_called_once()

    def test_attribute_delegation(
        self,
        wrapper: SklearnModelWrapper,
        mock_model: MagicMock,
    ) -> None:
        """Test attribute delegation."""
        mock_model.classes_ = [0, 1]

        assert wrapper.classes_ == [0, 1]


class TestMonitorSklearnModelDecorator:
    """Tests for monitor_sklearn_model decorator."""

    def test_decorator_function(self) -> None:
        """Test decorator on function."""
        @monitor_sklearn_model("test-model")
        def create_model() -> MagicMock:
            model = MagicMock()
            model.predict.return_value = np.array([1])
            return model

        wrapped = create_model()
        assert isinstance(wrapped, SklearnModelWrapper)

    def test_decorator_model(self) -> None:
        """Test decorator on model instance."""
        model = MagicMock()
        model.predict.return_value = np.array([1])

        decorator = monitor_sklearn_model("test-model")
        wrapped = decorator(model)

        assert isinstance(wrapped, SklearnModelWrapper)


# ============================================================================
# PyTorch Integration Tests
# ============================================================================


class TestTrainingMetrics:
    """Tests for TrainingMetrics dataclass."""

    def test_creation(self) -> None:
        """Test metrics creation."""
        metrics = TrainingMetrics(
            epoch=1,
            step=100,
            loss=0.5,
            metrics={"accuracy": 0.95},
        )

        assert metrics.epoch == 1
        assert metrics.loss == 0.5


class TestInferenceRecord:
    """Tests for InferenceRecord dataclass."""

    def test_creation(self) -> None:
        """Test record creation."""
        record = InferenceRecord(
            inference_id="inf-123",
            model_id="model-1",
            inputs={"shape": [1, 10]},
            outputs={"shape": [1, 5]},
            latency_ms=15.5,
        )

        assert record.latency_ms == 15.5


class TestPyTorchMonitor:
    """Tests for PyTorchMonitor."""

    @pytest.fixture
    def mock_client(self) -> MagicMock:
        """Create mock client."""
        return MagicMock()

    @pytest.fixture
    def monitor(self, mock_client: MagicMock) -> PyTorchMonitor:
        """Create monitor instance."""
        return PyTorchMonitor(
            model_id="test-model",
            sentinel_client=mock_client,
            batch_size=5,
        )

    def test_log_training(self, monitor: PyTorchMonitor) -> None:
        """Test logging training metrics."""
        record = monitor.log_training(
            epoch=1,
            step=100,
            loss=0.5,
            metrics={"accuracy": 0.9},
        )

        assert record.epoch == 1
        assert record.loss == 0.5

    def test_log_inference(self, monitor: PyTorchMonitor) -> None:
        """Test logging inference."""
        inputs = np.array([[1.0, 2.0, 3.0]])
        outputs = np.array([[0.1, 0.9]])

        record = monitor.log_inference(inputs, outputs, latency_ms=10.0)

        assert record is not None
        assert record.latency_ms == 10.0

    def test_extract_tensor_info(self, monitor: PyTorchMonitor) -> None:
        """Test tensor info extraction."""
        tensor = np.array([[1.0, 2.0], [3.0, 4.0]])
        info = monitor._extract_tensor_info(tensor)

        assert info["shape"] == [2, 2]
        assert info["mean"] == 2.5

    def test_sampling(self) -> None:
        """Test inference sampling."""
        monitor = PyTorchMonitor(model_id="test", sample_rate=0.0)

        record = monitor.log_inference(np.array([1.0]), np.array([0.5]))

        assert record is None

    def test_get_stats(self, monitor: PyTorchMonitor) -> None:
        """Test getting statistics."""
        monitor.log_training(1, 1, 0.5)
        monitor.log_inference(np.array([1.0]), np.array([0.5]))

        stats = monitor.get_stats()

        assert stats["total_inferences"] == 1


class TestInferenceContext:
    """Tests for InferenceContext."""

    def test_context_manager(self) -> None:
        """Test context manager timing."""
        monitor = PyTorchMonitor(model_id="test")
        ctx = InferenceContext(monitor)

        with ctx:
            ctx.capture(np.array([1.0]), np.array([0.5]))

        # Record should be created
        assert monitor._inference_count == 1


class TestSentinelCallback:
    """Tests for SentinelCallback (PyTorch Lightning)."""

    def test_creation(self) -> None:
        """Test callback creation."""
        callback = SentinelCallback(model_id="test")

        assert callback.monitor.model_id == "test"

    def test_on_train_batch_end(self) -> None:
        """Test batch end callback."""
        callback = SentinelCallback(model_id="test", log_every_n_steps=1)

        trainer = MagicMock()
        trainer.current_epoch = 0
        trainer.callback_metrics = {}

        outputs = {"loss": 0.5}

        callback.on_train_batch_end(trainer, MagicMock(), outputs, None, 0)

        assert len(callback.monitor._training_metrics) == 1


# ============================================================================
# TensorFlow Integration Tests
# ============================================================================


class TestEpochMetrics:
    """Tests for EpochMetrics dataclass."""

    def test_creation(self) -> None:
        """Test metrics creation."""
        metrics = EpochMetrics(
            epoch=1,
            metrics={"loss": 0.5, "accuracy": 0.9},
            val_metrics={"loss": 0.6, "accuracy": 0.88},
            duration_seconds=30.5,
        )

        assert metrics.epoch == 1
        assert metrics.metrics["loss"] == 0.5


class TestTFPredictionRecord:
    """Tests for TFPredictionRecord dataclass."""

    def test_creation(self) -> None:
        """Test record creation."""
        record = TFPredictionRecord(
            prediction_id="pred-123",
            model_id="model-1",
            input_shape=(32, 10),
            output_shape=(32, 5),
            latency_ms=25.0,
        )

        assert record.input_shape == (32, 10)


class TestTensorFlowMonitor:
    """Tests for TensorFlowMonitor."""

    @pytest.fixture
    def mock_client(self) -> MagicMock:
        """Create mock client."""
        return MagicMock()

    @pytest.fixture
    def monitor(self, mock_client: MagicMock) -> TensorFlowMonitor:
        """Create monitor instance."""
        return TensorFlowMonitor(
            model_id="test-model",
            sentinel_client=mock_client,
            batch_size=5,
        )

    def test_log_predictions(self, monitor: TensorFlowMonitor) -> None:
        """Test logging predictions."""
        inputs = np.array([[1.0, 2.0, 3.0]])
        predictions = np.array([[0.1, 0.9]])

        record = monitor.log_predictions(inputs, predictions, latency_ms=20.0)

        assert record is not None
        assert record.input_shape == (1, 3)
        assert record.output_shape == (1, 2)

    def test_log_epoch(
        self,
        monitor: TensorFlowMonitor,
        mock_client: MagicMock,
    ) -> None:
        """Test logging epoch metrics."""
        record = monitor.log_epoch(
            epoch=1,
            metrics={"loss": 0.5},
            val_metrics={"loss": 0.6},
        )

        assert record.epoch == 1
        mock_client.log_epoch_metrics.assert_called_once()

    def test_sampling(self) -> None:
        """Test prediction sampling."""
        monitor = TensorFlowMonitor(model_id="test", sample_rate=0.0)

        record = monitor.log_predictions(np.array([[1.0]]), np.array([[0.5]]))

        assert record is None

    def test_create_callback(self, monitor: TensorFlowMonitor) -> None:
        """Test callback creation."""
        callback = monitor.create_callback()

        assert isinstance(callback, SentinelKerasCallback)
        assert callback.monitor is monitor

    def test_get_stats(self, monitor: TensorFlowMonitor) -> None:
        """Test getting statistics."""
        monitor.log_predictions(np.array([[1.0]]), np.array([[0.5]]))
        monitor.log_epoch(1, {"loss": 0.5})

        stats = monitor.get_stats()

        assert stats["total_predictions"] == 1
        assert stats["epochs_logged"] == 1

    def test_set_reference_data(
        self,
        monitor: TensorFlowMonitor,
        mock_client: MagicMock,
    ) -> None:
        """Test setting reference data."""
        X = np.array([[1.0, 2.0], [3.0, 4.0]])
        y = np.array([0, 1])

        monitor.set_reference_data(X, y)

        mock_client.set_reference_data.assert_called_once()


class TestSentinelKerasCallback:
    """Tests for SentinelKerasCallback."""

    def test_creation_with_model_id(self) -> None:
        """Test callback creation with model_id."""
        callback = SentinelKerasCallback(model_id="test-model")

        assert callback.monitor.model_id == "test-model"

    def test_creation_with_monitor(self) -> None:
        """Test callback creation with existing monitor."""
        monitor = TensorFlowMonitor(model_id="test")
        callback = SentinelKerasCallback(monitor=monitor)

        assert callback.monitor is monitor

    def test_creation_requires_arg(self) -> None:
        """Test callback requires model_id or monitor."""
        with pytest.raises(ValueError):
            SentinelKerasCallback()

    def test_on_epoch_end(self) -> None:
        """Test epoch end callback."""
        callback = SentinelKerasCallback(model_id="test")
        callback._epoch_start_time = 0.0

        logs = {"loss": 0.5, "accuracy": 0.9, "val_loss": 0.6, "val_accuracy": 0.88}

        with patch("time.perf_counter", return_value=1.0):
            callback.on_epoch_end(1, logs)

        assert len(callback.monitor._epoch_metrics) == 1
        record = callback.monitor._epoch_metrics[0]
        assert record.metrics["loss"] == 0.5
        assert record.val_metrics["loss"] == 0.6


class TestMonitoredModel:
    """Tests for MonitoredModel (TensorFlow wrapper)."""

    @pytest.fixture
    def mock_keras_model(self) -> MagicMock:
        """Create mock Keras model."""
        model = MagicMock()
        model.predict.return_value = np.array([[0.1, 0.9], [0.8, 0.2]])
        return model

    @pytest.fixture
    def wrapped(self, mock_keras_model: MagicMock) -> MonitoredModel:
        """Create wrapped model."""
        monitor = TensorFlowMonitor(model_id="test")
        return MonitoredModel(mock_keras_model, monitor)

    def test_predict(
        self,
        wrapped: MonitoredModel,
        mock_keras_model: MagicMock,
    ) -> None:
        """Test predict with monitoring."""
        X = np.array([[1.0, 2.0], [3.0, 4.0]])

        result = wrapped.predict(X)

        mock_keras_model.predict.assert_called_once()
        assert result.shape == (2, 2)

    def test_fit_with_callback(
        self,
        wrapped: MonitoredModel,
        mock_keras_model: MagicMock,
    ) -> None:
        """Test fit adds callback."""
        X = np.array([[1.0, 2.0], [3.0, 4.0]])
        y = np.array([0, 1])

        wrapped.fit(X, y)

        # Check callback was added
        call_kwargs = mock_keras_model.fit.call_args.kwargs
        assert "callbacks" in call_kwargs
        assert len(call_kwargs["callbacks"]) >= 1

    def test_attribute_delegation(
        self,
        wrapped: MonitoredModel,
        mock_keras_model: MagicMock,
    ) -> None:
        """Test attribute delegation."""
        mock_keras_model.layers = ["layer1", "layer2"]

        assert wrapped.layers == ["layer1", "layer2"]


class TestMonitorTensorFlowModelDecorator:
    """Tests for monitor_tensorflow_model decorator."""

    def test_decorator_function(self) -> None:
        """Test decorator on function."""
        @monitor_tensorflow_model("test-model")
        def create_model() -> MagicMock:
            model = MagicMock()
            model.predict.return_value = np.array([[0.5]])
            return model

        wrapped = create_model()
        assert isinstance(wrapped, MonitoredModel)

    def test_decorator_model(self) -> None:
        """Test decorator on model instance."""
        model = MagicMock()
        model.predict.return_value = np.array([[0.5]])

        decorator = monitor_tensorflow_model("test-model")
        wrapped = decorator(model)

        assert isinstance(wrapped, MonitoredModel)


# ============================================================================
# Cross-Framework Tests
# ============================================================================


class TestFrameworkIntegration:
    """Tests for cross-framework compatibility."""

    def test_all_monitors_have_flush(self) -> None:
        """Test all monitors have flush method."""
        sklearn_monitor = SklearnMonitor(model_id="test")
        pytorch_monitor = PyTorchMonitor(model_id="test")
        tf_monitor = TensorFlowMonitor(model_id="test")

        # All should have flush method
        assert hasattr(sklearn_monitor, "flush")
        assert hasattr(pytorch_monitor, "flush")
        assert hasattr(tf_monitor, "flush")

    def test_all_monitors_have_get_stats(self) -> None:
        """Test all monitors have get_stats method."""
        sklearn_monitor = SklearnMonitor(model_id="test")
        pytorch_monitor = PyTorchMonitor(model_id="test")
        tf_monitor = TensorFlowMonitor(model_id="test")

        # All should have get_stats method
        sklearn_stats = sklearn_monitor.get_stats()
        pytorch_stats = pytorch_monitor.get_stats()
        tf_stats = tf_monitor.get_stats()

        # All should include model_id
        assert sklearn_stats["model_id"] == "test"
        assert pytorch_stats["model_id"] == "test"
        assert tf_stats["model_id"] == "test"

    def test_all_monitors_support_sampling(self) -> None:
        """Test all monitors support sampling."""
        sklearn_monitor = SklearnMonitor(model_id="test", sample_rate=0.5)
        pytorch_monitor = PyTorchMonitor(model_id="test", sample_rate=0.5)
        tf_monitor = TensorFlowMonitor(model_id="test", sample_rate=0.5)

        assert sklearn_monitor.sample_rate == 0.5
        assert pytorch_monitor.sample_rate == 0.5
        assert tf_monitor.sample_rate == 0.5

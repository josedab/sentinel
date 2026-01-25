"""Tests for the metrics collector."""

import asyncio
from datetime import datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sentinel.core.models import (
    Alert,
    DriftReport,
    DriftResult,
    ModelConfig,
)
from sentinel.core.types import AlertSeverity, DataType, DriftStatus
from sentinel.metrics.collectors import DRIFT_STATUS_MAP, MetricsCollector


@pytest.fixture
def mock_storage() -> AsyncMock:
    """Create a mock storage backend."""
    storage = AsyncMock()

    # Default return values
    storage.list_models.return_value = ([], 0)
    storage.get_prediction_count.return_value = 0
    storage.get_latest_drift_report.return_value = None
    storage.list_alerts.return_value = ([], 0)

    return storage


@pytest.fixture
def collector(mock_storage: AsyncMock) -> MetricsCollector:
    """Create a metrics collector with mock storage."""
    return MetricsCollector(storage=mock_storage, collect_interval=0.1)


@pytest.fixture
def sample_model() -> ModelConfig:
    """Create a sample model configuration."""
    return ModelConfig(
        id="model-123",
        name="test-model",
        features=[],
        created_at=datetime.now(),
        prediction_type="classification",
    )


@pytest.fixture
def sample_drift_report() -> DriftReport:
    """Create a sample drift report."""
    now = datetime.now()
    return DriftReport(
        id="report-123",
        model_id="model-123",
        timestamp=now,
        reference_start=now,
        reference_end=now,
        current_start=now,
        current_end=now,
        overall_status=DriftStatus.WARNING,
        overall_score=0.15,
        n_reference=1000,
        n_current=500,
        feature_results=[
            DriftResult(
                feature_name="feature1",
                detector_type="ks_test",
                statistic=0.15,
                drift_score=0.15,
                status=DriftStatus.WARNING,
            ),
            DriftResult(
                feature_name="feature2",
                detector_type="ks_test",
                statistic=0.05,
                drift_score=0.05,
                status=DriftStatus.NO_DRIFT,
            ),
        ],
    )


class TestDriftStatusMap:
    """Tests for drift status mapping."""

    def test_no_drift_maps_to_zero(self) -> None:
        """NO_DRIFT status maps to 0."""
        assert DRIFT_STATUS_MAP[DriftStatus.NO_DRIFT] == 0

    def test_warning_maps_to_one(self) -> None:
        """WARNING status maps to 1."""
        assert DRIFT_STATUS_MAP[DriftStatus.WARNING] == 1

    def test_critical_maps_to_two(self) -> None:
        """CRITICAL status maps to 2."""
        assert DRIFT_STATUS_MAP[DriftStatus.CRITICAL] == 2

    def test_unknown_maps_to_negative_one(self) -> None:
        """UNKNOWN status maps to -1."""
        assert DRIFT_STATUS_MAP[DriftStatus.UNKNOWN] == -1


class TestMetricsCollectorInit:
    """Tests for MetricsCollector initialization."""

    def test_init_with_defaults(self, mock_storage: AsyncMock) -> None:
        """Collector initializes with default interval."""
        collector = MetricsCollector(storage=mock_storage)
        assert collector._collect_interval == 30.0
        assert collector._running is False
        assert collector._task is None

    def test_init_with_custom_interval(self, mock_storage: AsyncMock) -> None:
        """Collector accepts custom interval."""
        collector = MetricsCollector(storage=mock_storage, collect_interval=60.0)
        assert collector._collect_interval == 60.0

    def test_is_running_initially_false(self, collector: MetricsCollector) -> None:
        """Collector is not running initially."""
        assert collector.is_running is False


class TestMetricsCollectorLifecycle:
    """Tests for collector start/stop lifecycle."""

    @pytest.mark.asyncio
    async def test_start_sets_running_flag(self, collector: MetricsCollector) -> None:
        """Start sets running flag to True."""
        await collector.start()
        try:
            assert collector.is_running is True
            assert collector._task is not None
        finally:
            await collector.stop()

    @pytest.mark.asyncio
    async def test_start_twice_is_safe(self, collector: MetricsCollector) -> None:
        """Starting twice does not create duplicate tasks."""
        await collector.start()
        task1 = collector._task

        await collector.start()
        task2 = collector._task

        try:
            assert task1 is task2
        finally:
            await collector.stop()

    @pytest.mark.asyncio
    async def test_stop_clears_running_flag(self, collector: MetricsCollector) -> None:
        """Stop clears running flag."""
        await collector.start()
        await collector.stop()

        assert collector.is_running is False
        assert collector._task is None

    @pytest.mark.asyncio
    async def test_stop_without_start_is_safe(
        self, collector: MetricsCollector
    ) -> None:
        """Stopping without starting is safe."""
        await collector.stop()  # Should not raise
        assert collector.is_running is False


class TestMetricsCollection:
    """Tests for metric collection."""

    @pytest.mark.asyncio
    async def test_collects_model_count(
        self,
        mock_storage: AsyncMock,
        sample_model: ModelConfig,
    ) -> None:
        """Collector updates MODELS_TOTAL gauge."""
        mock_storage.list_models.return_value = ([sample_model], 1)
        mock_storage.get_prediction_count.return_value = 0
        mock_storage.get_latest_drift_report.return_value = None

        collector = MetricsCollector(storage=mock_storage, collect_interval=0.1)

        with patch("sentinel.metrics.collectors.MODELS_TOTAL") as mock_gauge:
            await collector._collect_model_metrics()
            mock_gauge.set.assert_called_with(1)

    @pytest.mark.asyncio
    async def test_collects_prediction_count_delta(
        self,
        mock_storage: AsyncMock,
        sample_model: ModelConfig,
    ) -> None:
        """Collector increments PREDICTIONS_TOTAL by delta."""
        mock_storage.list_models.return_value = ([sample_model], 1)
        mock_storage.get_prediction_count.return_value = 100
        mock_storage.get_latest_drift_report.return_value = None

        collector = MetricsCollector(storage=mock_storage, collect_interval=0.1)
        collector._model_prediction_counts["model-123"] = 50  # Previous count

        with patch("sentinel.metrics.collectors.PREDICTIONS_TOTAL") as mock_counter:
            mock_labels = MagicMock()
            mock_counter.labels.return_value = mock_labels

            await collector._collect_model_metrics()

            mock_counter.labels.assert_called_with(
                model_id="model-123",
                model_name="test-model",
            )
            mock_labels.inc.assert_called_with(50)  # 100 - 50 = 50

    @pytest.mark.asyncio
    async def test_collects_drift_status(
        self,
        mock_storage: AsyncMock,
        sample_model: ModelConfig,
        sample_drift_report: DriftReport,
    ) -> None:
        """Collector updates DRIFT_STATUS gauge."""
        mock_storage.list_models.return_value = ([sample_model], 1)
        mock_storage.get_prediction_count.return_value = 0
        mock_storage.get_latest_drift_report.return_value = sample_drift_report

        collector = MetricsCollector(storage=mock_storage, collect_interval=0.1)

        with patch("sentinel.metrics.collectors.DRIFT_STATUS") as mock_gauge:
            mock_labels = MagicMock()
            mock_gauge.labels.return_value = mock_labels

            await collector._collect_model_metrics()

            mock_gauge.labels.assert_called_with(
                model_id="model-123",
                model_name="test-model",
            )
            mock_labels.set.assert_called_with(1)  # WARNING = 1

    @pytest.mark.asyncio
    async def test_collects_drift_scores_per_feature(
        self,
        mock_storage: AsyncMock,
        sample_model: ModelConfig,
        sample_drift_report: DriftReport,
    ) -> None:
        """Collector updates DRIFT_SCORE gauge per feature."""
        mock_storage.list_models.return_value = ([sample_model], 1)
        mock_storage.get_prediction_count.return_value = 0
        mock_storage.get_latest_drift_report.return_value = sample_drift_report

        collector = MetricsCollector(storage=mock_storage, collect_interval=0.1)

        with patch("sentinel.metrics.collectors.DRIFT_SCORE") as mock_gauge:
            mock_labels = MagicMock()
            mock_gauge.labels.return_value = mock_labels

            await collector._collect_model_metrics()

            # Check both features were set
            assert mock_gauge.labels.call_count == 2

    @pytest.mark.asyncio
    async def test_collects_alert_counts(
        self,
        mock_storage: AsyncMock,
    ) -> None:
        """Collector updates ALERTS_TOTAL gauge."""
        # Mock returns different counts for different queries
        mock_storage.list_alerts.return_value = ([], 5)

        collector = MetricsCollector(storage=mock_storage, collect_interval=0.1)

        with patch("sentinel.metrics.collectors.ALERTS_TOTAL") as mock_gauge:
            mock_labels = MagicMock()
            mock_gauge.labels.return_value = mock_labels

            await collector._collect_alert_metrics()

            # Should be called for each severity x acknowledged combination
            assert mock_gauge.labels.call_count >= 1


class TestIncrementPredictions:
    """Tests for direct prediction increment."""

    def test_increment_predictions(self, collector: MetricsCollector) -> None:
        """increment_predictions updates counter directly."""
        with patch("sentinel.metrics.collectors.PREDICTIONS_TOTAL") as mock_counter:
            mock_labels = MagicMock()
            mock_counter.labels.return_value = mock_labels

            collector.increment_predictions(
                model_id="model-123",
                model_name="test-model",
                count=5,
            )

            mock_counter.labels.assert_called_with(
                model_id="model-123",
                model_name="test-model",
            )
            mock_labels.inc.assert_called_with(5)

    def test_increment_predictions_default_count(
        self, collector: MetricsCollector
    ) -> None:
        """increment_predictions defaults to count=1."""
        with patch("sentinel.metrics.collectors.PREDICTIONS_TOTAL") as mock_counter:
            mock_labels = MagicMock()
            mock_counter.labels.return_value = mock_labels

            collector.increment_predictions(
                model_id="model-123",
                model_name="test-model",
            )

            mock_labels.inc.assert_called_with(1)


class TestCollectionLoop:
    """Tests for the background collection loop."""

    @pytest.mark.asyncio
    async def test_collection_loop_runs_periodically(
        self,
        mock_storage: AsyncMock,
    ) -> None:
        """Collection loop runs at specified interval."""
        mock_storage.list_models.return_value = ([], 0)
        mock_storage.list_alerts.return_value = ([], 0)

        collector = MetricsCollector(storage=mock_storage, collect_interval=0.05)

        await collector.start()
        await asyncio.sleep(0.15)  # Wait for a few cycles
        await collector.stop()

        # Should have been called multiple times
        assert mock_storage.list_models.call_count >= 2

    @pytest.mark.asyncio
    async def test_collection_loop_handles_errors(
        self,
        mock_storage: AsyncMock,
    ) -> None:
        """Collection loop continues after errors."""
        mock_storage.list_models.side_effect = [
            Exception("Test error"),
            ([], 0),
        ]
        mock_storage.list_alerts.return_value = ([], 0)

        collector = MetricsCollector(storage=mock_storage, collect_interval=0.05)

        await collector.start()
        await asyncio.sleep(0.12)  # Wait for retry
        await collector.stop()

        # Should have retried after error
        assert mock_storage.list_models.call_count >= 2

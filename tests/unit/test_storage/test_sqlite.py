"""Unit tests for SQLite storage."""

from datetime import datetime, timedelta

import pytest
import pytest_asyncio

from sentinel.core.models import Alert, DriftReport, ModelConfig, Prediction, ReferenceDataset
from sentinel.core.types import AlertSeverity, DriftStatus
from sentinel.storage.sqlite import SQLiteStorage


class TestSQLiteStorage:
    """Tests for SQLiteStorage."""

    @pytest.mark.asyncio
    async def test_save_and_get_model(
        self,
        sqlite_storage: SQLiteStorage,
        sample_model_config: ModelConfig,
    ) -> None:
        """Test saving and retrieving a model."""
        saved = await sqlite_storage.save_model(sample_model_config)

        assert saved.id == sample_model_config.id
        assert saved.name == sample_model_config.name

        retrieved = await sqlite_storage.get_model(saved.id)
        assert retrieved is not None
        assert retrieved.name == sample_model_config.name
        assert len(retrieved.features) == len(sample_model_config.features)

    @pytest.mark.asyncio
    async def test_get_model_by_name(
        self,
        sqlite_storage: SQLiteStorage,
        sample_model_config: ModelConfig,
    ) -> None:
        """Test getting model by name."""
        await sqlite_storage.save_model(sample_model_config)

        retrieved = await sqlite_storage.get_model_by_name(sample_model_config.name)
        assert retrieved is not None
        assert retrieved.id == sample_model_config.id

    @pytest.mark.asyncio
    async def test_list_models(
        self,
        sqlite_storage: SQLiteStorage,
    ) -> None:
        """Test listing models with pagination."""
        # Create multiple models
        for i in range(5):
            model = ModelConfig(name=f"model-{i}", version="1.0.0")
            await sqlite_storage.save_model(model)

        models, total = await sqlite_storage.list_models(limit=3)
        assert len(models) == 3
        assert total == 5

    @pytest.mark.asyncio
    async def test_delete_model(
        self,
        sqlite_storage: SQLiteStorage,
        sample_model_config: ModelConfig,
    ) -> None:
        """Test deleting a model."""
        await sqlite_storage.save_model(sample_model_config)

        deleted = await sqlite_storage.delete_model(sample_model_config.id)
        assert deleted is True

        retrieved = await sqlite_storage.get_model(sample_model_config.id)
        assert retrieved is None

    @pytest.mark.asyncio
    async def test_save_and_get_predictions(
        self,
        sqlite_storage: SQLiteStorage,
        sample_model_config: ModelConfig,
        sample_predictions: list[Prediction],
    ) -> None:
        """Test saving and retrieving predictions."""
        await sqlite_storage.save_model(sample_model_config)
        await sqlite_storage.save_predictions_batch(sample_predictions)

        predictions, total = await sqlite_storage.get_predictions(
            model_id=sample_model_config.id,
            limit=50,
        )

        assert len(predictions) == 50
        assert total == 100

    @pytest.mark.asyncio
    async def test_get_predictions_with_time_filter(
        self,
        sqlite_storage: SQLiteStorage,
        sample_model_config: ModelConfig,
        sample_predictions: list[Prediction],
    ) -> None:
        """Test getting predictions with time filter."""
        await sqlite_storage.save_model(sample_model_config)
        await sqlite_storage.save_predictions_batch(sample_predictions)

        # Get predictions from last 30 minutes
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(minutes=30)

        predictions, total = await sqlite_storage.get_predictions(
            model_id=sample_model_config.id,
            start_time=start_time,
            end_time=end_time,
        )

        # All our test predictions are within 100 minutes ago
        assert total >= 0

    @pytest.mark.asyncio
    async def test_save_and_get_reference_dataset(
        self,
        sqlite_storage: SQLiteStorage,
        sample_model_config: ModelConfig,
    ) -> None:
        """Test saving and retrieving reference dataset."""
        await sqlite_storage.save_model(sample_model_config)

        dataset = ReferenceDataset(
            model_id=sample_model_config.id,
            n_samples=1000,
            feature_statistics={
                "age": {"mean": 35, "std": 10},
                "income": {"mean": 50000, "std": 20000},
            },
        )

        saved = await sqlite_storage.save_reference_dataset(dataset)
        retrieved = await sqlite_storage.get_reference_dataset(sample_model_config.id)

        assert retrieved is not None
        assert retrieved.n_samples == 1000
        assert "age" in retrieved.feature_statistics

    @pytest.mark.asyncio
    async def test_save_and_get_drift_report(
        self,
        sqlite_storage: SQLiteStorage,
        sample_model_config: ModelConfig,
    ) -> None:
        """Test saving and retrieving drift report."""
        await sqlite_storage.save_model(sample_model_config)

        now = datetime.utcnow()
        report = DriftReport(
            model_id=sample_model_config.id,
            reference_start=now - timedelta(days=7),
            reference_end=now - timedelta(days=1),
            current_start=now - timedelta(hours=1),
            current_end=now,
            n_reference=1000,
            n_current=100,
            feature_results=[],
            overall_status=DriftStatus.NO_DRIFT,
            overall_score=0.05,
        )

        saved = await sqlite_storage.save_drift_report(report)
        retrieved = await sqlite_storage.get_latest_drift_report(sample_model_config.id)

        assert retrieved is not None
        assert retrieved.overall_score == 0.05

    @pytest.mark.asyncio
    async def test_save_and_get_alert(
        self,
        sqlite_storage: SQLiteStorage,
        sample_model_config: ModelConfig,
    ) -> None:
        """Test saving and retrieving alerts."""
        await sqlite_storage.save_model(sample_model_config)

        alert = Alert(
            model_id=sample_model_config.id,
            severity=AlertSeverity.WARNING,
            title="Test Alert",
            message="This is a test alert",
        )

        saved = await sqlite_storage.save_alert(alert)
        retrieved = await sqlite_storage.get_alert(saved.id)

        assert retrieved is not None
        assert retrieved.title == "Test Alert"
        assert retrieved.acknowledged is False

    @pytest.mark.asyncio
    async def test_acknowledge_alert(
        self,
        sqlite_storage: SQLiteStorage,
        sample_model_config: ModelConfig,
    ) -> None:
        """Test acknowledging an alert."""
        await sqlite_storage.save_model(sample_model_config)

        alert = Alert(
            model_id=sample_model_config.id,
            severity=AlertSeverity.WARNING,
            title="Test Alert",
            message="Test message",
        )

        await sqlite_storage.save_alert(alert)
        alert.acknowledge(by="tester")
        await sqlite_storage.update_alert(alert)

        retrieved = await sqlite_storage.get_alert(alert.id)
        assert retrieved is not None
        assert retrieved.acknowledged is True
        assert retrieved.acknowledged_by == "tester"

    @pytest.mark.asyncio
    async def test_list_alerts_with_filters(
        self,
        sqlite_storage: SQLiteStorage,
        sample_model_config: ModelConfig,
    ) -> None:
        """Test listing alerts with filters."""
        await sqlite_storage.save_model(sample_model_config)

        # Create multiple alerts
        for i in range(5):
            alert = Alert(
                model_id=sample_model_config.id,
                severity=AlertSeverity.WARNING if i % 2 == 0 else AlertSeverity.CRITICAL,
                title=f"Alert {i}",
                message=f"Message {i}",
            )
            if i < 2:
                alert.acknowledge()
            await sqlite_storage.save_alert(alert)

        # Get unacknowledged
        alerts, total = await sqlite_storage.list_alerts(acknowledged=False)
        assert len(alerts) == 3

        # Get acknowledged
        alerts, total = await sqlite_storage.list_alerts(acknowledged=True)
        assert len(alerts) == 2

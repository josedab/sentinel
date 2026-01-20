"""Tests for in-memory storage backend."""

from datetime import datetime, timedelta

import pytest
import pytest_asyncio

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
from sentinel.storage.memory import MemoryStorage


@pytest_asyncio.fixture
async def storage() -> MemoryStorage:
    """Provide in-memory storage for tests."""
    storage = MemoryStorage()
    await storage.initialize()
    yield storage
    await storage.close()


@pytest.fixture
def sample_model() -> ModelConfig:
    """Create a sample model configuration."""
    return ModelConfig(
        name="test-model",
        version="1.0.0",
        features=[
            Feature(name="age", data_type=DataType.NUMERIC),
            Feature(name="income", data_type=DataType.NUMERIC),
        ],
    )


@pytest.fixture
def sample_prediction(sample_model: ModelConfig) -> Prediction:
    """Create a sample prediction."""
    return Prediction(
        model_id=sample_model.id,
        features={"age": 30, "income": 50000},
        prediction=1,
        prediction_proba=[0.3, 0.7],
    )


@pytest.fixture
def sample_reference_dataset(sample_model: ModelConfig) -> ReferenceDataset:
    """Create a sample reference dataset."""
    return ReferenceDataset(
        model_id=sample_model.id,
        n_samples=1000,
        feature_statistics={
            "age": {"mean": 35, "std": 10},
            "income": {"mean": 55000, "std": 20000},
        },
    )


@pytest.fixture
def sample_drift_report(sample_model: ModelConfig) -> DriftReport:
    """Create a sample drift report."""
    now = datetime.utcnow()
    return DriftReport(
        model_id=sample_model.id,
        reference_start=now - timedelta(days=30),
        reference_end=now - timedelta(days=1),
        current_start=now - timedelta(hours=1),
        current_end=now,
        n_reference=1000,
        n_current=100,
        feature_results=[
            DriftResult(
                feature_name="age",
                detector_type="psi",
                statistic=0.05,
                drift_score=0.05,
                status=DriftStatus.NO_DRIFT,
            ),
        ],
        overall_status=DriftStatus.NO_DRIFT,
        overall_score=0.05,
    )


@pytest.fixture
def sample_alert(sample_model: ModelConfig) -> Alert:
    """Create a sample alert."""
    return Alert(
        model_id=sample_model.id,
        severity=AlertSeverity.WARNING,
        title="Test Alert",
        message="Test alert message",
    )


class TestMemoryStorageInitialization:
    """Tests for storage initialization."""

    @pytest.mark.asyncio
    async def test_initialize(self) -> None:
        """Test storage initialization."""
        storage = MemoryStorage()
        await storage.initialize()
        assert storage._models == {}
        await storage.close()

    @pytest.mark.asyncio
    async def test_close(self, storage: MemoryStorage) -> None:
        """Test storage close."""
        await storage.close()
        # Should not raise any errors

    def test_clear(self, storage: MemoryStorage) -> None:
        """Test clearing all stored data."""
        storage._models["test"] = ModelConfig(name="test", version="1.0")
        storage.clear()
        assert storage._models == {}
        assert storage._predictions == {}
        assert storage._reference_datasets == {}
        assert storage._drift_reports == {}
        assert storage._alerts == []


class TestModelOperations:
    """Tests for model CRUD operations."""

    @pytest.mark.asyncio
    async def test_save_model(
        self, storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test saving a model."""
        result = await storage.save_model(sample_model)

        assert result == sample_model
        assert sample_model.id in storage._models
        assert sample_model.id in storage._predictions
        assert sample_model.id in storage._reference_datasets
        assert sample_model.id in storage._drift_reports

    @pytest.mark.asyncio
    async def test_get_model(
        self, storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test getting a model by ID."""
        await storage.save_model(sample_model)

        result = await storage.get_model(sample_model.id)

        assert result == sample_model

    @pytest.mark.asyncio
    async def test_get_model_not_found(self, storage: MemoryStorage) -> None:
        """Test getting a non-existent model."""
        result = await storage.get_model("nonexistent")

        assert result is None

    @pytest.mark.asyncio
    async def test_get_model_by_name(
        self, storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test getting a model by name."""
        await storage.save_model(sample_model)

        result = await storage.get_model_by_name("test-model")

        assert result == sample_model

    @pytest.mark.asyncio
    async def test_get_model_by_name_not_found(self, storage: MemoryStorage) -> None:
        """Test getting a non-existent model by name."""
        result = await storage.get_model_by_name("nonexistent")

        assert result is None

    @pytest.mark.asyncio
    async def test_list_models(self, storage: MemoryStorage) -> None:
        """Test listing models with pagination."""
        models = [
            ModelConfig(name=f"model-{i}", version="1.0")
            for i in range(5)
        ]
        for m in models:
            await storage.save_model(m)

        result, total = await storage.list_models(limit=3, offset=0)

        assert len(result) == 3
        assert total == 5

    @pytest.mark.asyncio
    async def test_list_models_with_offset(self, storage: MemoryStorage) -> None:
        """Test listing models with offset."""
        models = [
            ModelConfig(name=f"model-{i}", version="1.0")
            for i in range(5)
        ]
        for m in models:
            await storage.save_model(m)

        result, total = await storage.list_models(limit=3, offset=3)

        assert len(result) == 2
        assert total == 5

    @pytest.mark.asyncio
    async def test_delete_model(
        self, storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test deleting a model."""
        await storage.save_model(sample_model)

        result = await storage.delete_model(sample_model.id)

        assert result is True
        assert await storage.get_model(sample_model.id) is None

    @pytest.mark.asyncio
    async def test_delete_model_not_found(self, storage: MemoryStorage) -> None:
        """Test deleting a non-existent model."""
        result = await storage.delete_model("nonexistent")

        assert result is False

    @pytest.mark.asyncio
    async def test_delete_model_removes_associated_data(
        self, storage: MemoryStorage, sample_model: ModelConfig, sample_alert: Alert
    ) -> None:
        """Test deleting a model removes associated data."""
        await storage.save_model(sample_model)
        await storage.save_alert(sample_alert)

        await storage.delete_model(sample_model.id)

        alerts, _ = await storage.list_alerts(model_id=sample_model.id)
        assert len(alerts) == 0

    @pytest.mark.asyncio
    async def test_update_model(
        self, storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test updating a model."""
        await storage.save_model(sample_model)
        sample_model.description = "Updated description"

        result = await storage.update_model(sample_model)

        assert result.description == "Updated description"
        assert result.updated_at is not None


class TestPredictionOperations:
    """Tests for prediction operations."""

    @pytest.mark.asyncio
    async def test_save_prediction(
        self, storage: MemoryStorage, sample_model: ModelConfig, sample_prediction: Prediction
    ) -> None:
        """Test saving a single prediction."""
        await storage.save_model(sample_model)

        result = await storage.save_prediction(sample_prediction)

        assert result == sample_prediction
        assert sample_prediction in storage._predictions[sample_model.id]

    @pytest.mark.asyncio
    async def test_save_predictions_batch(
        self, storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test saving multiple predictions."""
        await storage.save_model(sample_model)
        predictions = [
            Prediction(
                model_id=sample_model.id,
                features={"age": 30 + i, "income": 50000 + i * 1000},
                prediction=i % 2,
            )
            for i in range(5)
        ]

        result = await storage.save_predictions_batch(predictions)

        assert len(result) == 5
        assert len(storage._predictions[sample_model.id]) == 5

    @pytest.mark.asyncio
    async def test_get_predictions(
        self, storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test getting predictions with time range."""
        await storage.save_model(sample_model)
        now = datetime.utcnow()
        predictions = [
            Prediction(
                model_id=sample_model.id,
                timestamp=now - timedelta(hours=i),
                features={"age": 30, "income": 50000},
                prediction=0,
            )
            for i in range(10)
        ]
        await storage.save_predictions_batch(predictions)

        result, total = await storage.get_predictions(
            sample_model.id,
            start_time=now - timedelta(hours=5),
            end_time=now,
        )

        assert total == 5
        assert len(result) == 5

    @pytest.mark.asyncio
    async def test_get_predictions_pagination(
        self, storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test getting predictions with pagination."""
        await storage.save_model(sample_model)
        predictions = [
            Prediction(
                model_id=sample_model.id,
                features={"age": 30, "income": 50000},
                prediction=0,
            )
            for _ in range(20)
        ]
        await storage.save_predictions_batch(predictions)

        result, total = await storage.get_predictions(sample_model.id, limit=5, offset=0)

        assert len(result) == 5
        assert total == 20

    @pytest.mark.asyncio
    async def test_get_prediction_count(
        self, storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test counting predictions."""
        await storage.save_model(sample_model)
        predictions = [
            Prediction(
                model_id=sample_model.id,
                features={"age": 30, "income": 50000},
                prediction=0,
            )
            for _ in range(10)
        ]
        await storage.save_predictions_batch(predictions)

        count = await storage.get_prediction_count(sample_model.id)

        assert count == 10

    @pytest.mark.asyncio
    async def test_delete_predictions(
        self, storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test deleting all predictions."""
        await storage.save_model(sample_model)
        predictions = [
            Prediction(
                model_id=sample_model.id,
                features={"age": 30, "income": 50000},
                prediction=0,
            )
            for _ in range(5)
        ]
        await storage.save_predictions_batch(predictions)

        deleted = await storage.delete_predictions(sample_model.id)

        assert deleted == 5
        count = await storage.get_prediction_count(sample_model.id)
        assert count == 0

    @pytest.mark.asyncio
    async def test_delete_predictions_before(
        self, storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test deleting predictions before a timestamp."""
        await storage.save_model(sample_model)
        now = datetime.utcnow()
        predictions = [
            Prediction(
                model_id=sample_model.id,
                timestamp=now - timedelta(hours=i),
                features={"age": 30, "income": 50000},
                prediction=0,
            )
            for i in range(10)
        ]
        await storage.save_predictions_batch(predictions)

        # Delete predictions older than 5 hours (timestamps at hours 6, 7, 8, 9)
        deleted = await storage.delete_predictions(
            sample_model.id, before=now - timedelta(hours=5)
        )

        # Predictions at indices 6-9 have timestamps older than cutoff
        assert deleted == 4


class TestReferenceDatasetOperations:
    """Tests for reference dataset operations."""

    @pytest.mark.asyncio
    async def test_save_reference_dataset(
        self, storage: MemoryStorage, sample_model: ModelConfig, sample_reference_dataset: ReferenceDataset
    ) -> None:
        """Test saving a reference dataset."""
        await storage.save_model(sample_model)

        result = await storage.save_reference_dataset(sample_reference_dataset)

        assert result == sample_reference_dataset

    @pytest.mark.asyncio
    async def test_get_reference_dataset(
        self, storage: MemoryStorage, sample_model: ModelConfig, sample_reference_dataset: ReferenceDataset
    ) -> None:
        """Test getting the latest reference dataset."""
        await storage.save_model(sample_model)
        await storage.save_reference_dataset(sample_reference_dataset)

        result = await storage.get_reference_dataset(sample_model.id)

        assert result == sample_reference_dataset

    @pytest.mark.asyncio
    async def test_get_reference_dataset_not_found(
        self, storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test getting reference dataset when none exists."""
        await storage.save_model(sample_model)

        result = await storage.get_reference_dataset(sample_model.id)

        assert result is None

    @pytest.mark.asyncio
    async def test_get_reference_dataset_returns_latest(
        self, storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test that get_reference_dataset returns the most recent."""
        await storage.save_model(sample_model)
        old_dataset = ReferenceDataset(
            model_id=sample_model.id,
            n_samples=500,
            feature_statistics={},
        )
        new_dataset = ReferenceDataset(
            model_id=sample_model.id,
            n_samples=1000,
            feature_statistics={},
        )
        await storage.save_reference_dataset(old_dataset)
        await storage.save_reference_dataset(new_dataset)

        result = await storage.get_reference_dataset(sample_model.id)

        assert result.n_samples == 1000

    @pytest.mark.asyncio
    async def test_get_reference_dataset_by_id(
        self, storage: MemoryStorage, sample_model: ModelConfig, sample_reference_dataset: ReferenceDataset
    ) -> None:
        """Test getting a reference dataset by its ID."""
        await storage.save_model(sample_model)
        await storage.save_reference_dataset(sample_reference_dataset)

        result = await storage.get_reference_dataset_by_id(sample_reference_dataset.id)

        assert result == sample_reference_dataset

    @pytest.mark.asyncio
    async def test_list_reference_datasets(
        self, storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test listing reference datasets."""
        await storage.save_model(sample_model)
        for i in range(5):
            dataset = ReferenceDataset(
                model_id=sample_model.id,
                n_samples=100 * (i + 1),
                feature_statistics={},
            )
            await storage.save_reference_dataset(dataset)

        result = await storage.list_reference_datasets(sample_model.id, limit=3)

        assert len(result) == 3


class TestDriftReportOperations:
    """Tests for drift report operations."""

    @pytest.mark.asyncio
    async def test_save_drift_report(
        self, storage: MemoryStorage, sample_model: ModelConfig, sample_drift_report: DriftReport
    ) -> None:
        """Test saving a drift report."""
        await storage.save_model(sample_model)

        result = await storage.save_drift_report(sample_drift_report)

        assert result == sample_drift_report

    @pytest.mark.asyncio
    async def test_get_drift_report(
        self, storage: MemoryStorage, sample_model: ModelConfig, sample_drift_report: DriftReport
    ) -> None:
        """Test getting a drift report by ID."""
        await storage.save_model(sample_model)
        await storage.save_drift_report(sample_drift_report)

        result = await storage.get_drift_report(sample_drift_report.id)

        assert result == sample_drift_report

    @pytest.mark.asyncio
    async def test_get_drift_report_not_found(self, storage: MemoryStorage) -> None:
        """Test getting a non-existent drift report."""
        result = await storage.get_drift_report("nonexistent")

        assert result is None

    @pytest.mark.asyncio
    async def test_get_latest_drift_report(
        self, storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test getting the latest drift report."""
        await storage.save_model(sample_model)
        now = datetime.utcnow()
        for i in range(3):
            report = DriftReport(
                model_id=sample_model.id,
                timestamp=now - timedelta(hours=i),
                reference_start=now - timedelta(days=30),
                reference_end=now - timedelta(days=1),
                current_start=now - timedelta(hours=1),
                current_end=now,
                n_reference=1000,
                n_current=100,
                feature_results=[],
                overall_status=DriftStatus.NO_DRIFT,
                overall_score=0.05 * i,
            )
            await storage.save_drift_report(report)

        result = await storage.get_latest_drift_report(sample_model.id)

        assert result.overall_score == 0.0  # Most recent has score 0.0

    @pytest.mark.asyncio
    async def test_get_latest_drift_report_not_found(
        self, storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test getting latest drift report when none exists."""
        await storage.save_model(sample_model)

        result = await storage.get_latest_drift_report(sample_model.id)

        assert result is None

    @pytest.mark.asyncio
    async def test_list_drift_reports(
        self, storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test listing drift reports with pagination."""
        await storage.save_model(sample_model)
        now = datetime.utcnow()
        for i in range(10):
            report = DriftReport(
                model_id=sample_model.id,
                timestamp=now - timedelta(hours=i),
                reference_start=now - timedelta(days=30),
                reference_end=now - timedelta(days=1),
                current_start=now - timedelta(hours=1),
                current_end=now,
                n_reference=1000,
                n_current=100,
                feature_results=[],
                overall_status=DriftStatus.NO_DRIFT,
                overall_score=0.05,
            )
            await storage.save_drift_report(report)

        result, total = await storage.list_drift_reports(sample_model.id, limit=5)

        assert len(result) == 5
        assert total == 10


class TestAlertOperations:
    """Tests for alert operations."""

    @pytest.mark.asyncio
    async def test_save_alert(
        self, storage: MemoryStorage, sample_alert: Alert
    ) -> None:
        """Test saving an alert."""
        result = await storage.save_alert(sample_alert)

        assert result == sample_alert
        assert sample_alert in storage._alerts

    @pytest.mark.asyncio
    async def test_get_alert(
        self, storage: MemoryStorage, sample_alert: Alert
    ) -> None:
        """Test getting an alert by ID."""
        await storage.save_alert(sample_alert)

        result = await storage.get_alert(sample_alert.id)

        assert result == sample_alert

    @pytest.mark.asyncio
    async def test_get_alert_not_found(self, storage: MemoryStorage) -> None:
        """Test getting a non-existent alert."""
        result = await storage.get_alert("nonexistent")

        assert result is None

    @pytest.mark.asyncio
    async def test_list_alerts(
        self, storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test listing alerts."""
        await storage.save_model(sample_model)
        for i in range(10):
            alert = Alert(
                model_id=sample_model.id,
                severity=AlertSeverity.WARNING,
                title=f"Alert {i}",
                message=f"Message {i}",
            )
            await storage.save_alert(alert)

        result, total = await storage.list_alerts(limit=5)

        assert len(result) == 5
        assert total == 10

    @pytest.mark.asyncio
    async def test_list_alerts_by_model(
        self, storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test filtering alerts by model."""
        other_model = ModelConfig(name="other-model", version="1.0")
        await storage.save_model(sample_model)
        await storage.save_model(other_model)

        for model in [sample_model, other_model]:
            for i in range(3):
                alert = Alert(
                    model_id=model.id,
                    severity=AlertSeverity.WARNING,
                    title=f"Alert {i}",
                    message=f"Message {i}",
                )
                await storage.save_alert(alert)

        result, total = await storage.list_alerts(model_id=sample_model.id)

        assert total == 3

    @pytest.mark.asyncio
    async def test_list_alerts_by_acknowledged(
        self, storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test filtering alerts by acknowledged status."""
        await storage.save_model(sample_model)
        for i in range(5):
            alert = Alert(
                model_id=sample_model.id,
                severity=AlertSeverity.WARNING,
                title=f"Alert {i}",
                message=f"Message {i}",
                acknowledged=i % 2 == 0,
            )
            await storage.save_alert(alert)

        result, total = await storage.list_alerts(acknowledged=False)

        assert total == 2

    @pytest.mark.asyncio
    async def test_update_alert(
        self, storage: MemoryStorage, sample_alert: Alert
    ) -> None:
        """Test updating an alert."""
        await storage.save_alert(sample_alert)
        sample_alert.acknowledge("test-user")

        result = await storage.update_alert(sample_alert)

        assert result.acknowledged is True
        assert result.acknowledged_by == "test-user"

    @pytest.mark.asyncio
    async def test_get_recent_alert_count(
        self, storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test counting recent alerts."""
        await storage.save_model(sample_model)
        now = datetime.utcnow()
        for i in range(5):
            alert = Alert(
                model_id=sample_model.id,
                timestamp=now - timedelta(minutes=i * 10),
                severity=AlertSeverity.WARNING,
                title=f"Alert {i}",
                message=f"Message {i}",
            )
            await storage.save_alert(alert)

        count = await storage.get_recent_alert_count(sample_model.id, window_minutes=30)

        assert count == 3

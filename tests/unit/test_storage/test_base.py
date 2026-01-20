"""Tests for storage base class."""

from abc import ABC
from datetime import datetime
from typing import Any

import pytest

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
from sentinel.storage.base import Storage


class ConcreteStorage(Storage):
    """Concrete implementation for testing abstract class."""

    def __init__(self) -> None:
        self.initialized = False
        self.closed = False
        self._models: dict[str, ModelConfig] = {}
        self._predictions: list[Prediction] = []
        self._reference_datasets: dict[str, ReferenceDataset] = {}
        self._drift_reports: list[DriftReport] = []
        self._alerts: list[Alert] = []

    async def initialize(self) -> None:
        """Initialize storage."""
        self.initialized = True

    async def close(self) -> None:
        """Close storage."""
        self.closed = True

    async def save_model(self, model: ModelConfig) -> ModelConfig:
        """Save a model."""
        self._models[model.id] = model
        return model

    async def get_model(self, model_id: str) -> ModelConfig | None:
        """Get a model by ID."""
        return self._models.get(model_id)

    async def get_model_by_name(self, name: str) -> ModelConfig | None:
        """Get a model by name."""
        for model in self._models.values():
            if model.name == name:
                return model
        return None

    async def list_models(
        self,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[ModelConfig], int]:
        """List models."""
        models = list(self._models.values())
        return models[offset : offset + limit], len(models)

    async def delete_model(self, model_id: str) -> bool:
        """Delete a model."""
        if model_id in self._models:
            del self._models[model_id]
            return True
        return False

    async def update_model(self, model: ModelConfig) -> ModelConfig:
        """Update a model."""
        self._models[model.id] = model
        return model

    async def save_prediction(self, prediction: Prediction) -> Prediction:
        """Save a prediction."""
        self._predictions.append(prediction)
        return prediction

    async def save_predictions_batch(
        self, predictions: list[Prediction]
    ) -> list[Prediction]:
        """Save predictions batch."""
        self._predictions.extend(predictions)
        return predictions

    async def get_predictions(
        self,
        model_id: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 1000,
        offset: int = 0,
    ) -> tuple[list[Prediction], int]:
        """Get predictions."""
        filtered = [p for p in self._predictions if p.model_id == model_id]
        if start_time:
            filtered = [p for p in filtered if p.timestamp >= start_time]
        if end_time:
            filtered = [p for p in filtered if p.timestamp < end_time]
        return filtered[offset : offset + limit], len(filtered)

    async def get_prediction_count(
        self,
        model_id: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> int:
        """Get prediction count."""
        filtered = [p for p in self._predictions if p.model_id == model_id]
        if start_time:
            filtered = [p for p in filtered if p.timestamp >= start_time]
        if end_time:
            filtered = [p for p in filtered if p.timestamp < end_time]
        return len(filtered)

    async def delete_predictions(
        self,
        model_id: str,
        before: datetime | None = None,
    ) -> int:
        """Delete predictions."""
        original_count = len(self._predictions)
        if before:
            self._predictions = [
                p
                for p in self._predictions
                if p.model_id != model_id or p.timestamp >= before
            ]
        else:
            self._predictions = [
                p for p in self._predictions if p.model_id != model_id
            ]
        return original_count - len(self._predictions)

    async def save_reference_dataset(
        self, dataset: ReferenceDataset
    ) -> ReferenceDataset:
        """Save reference dataset."""
        self._reference_datasets[dataset.model_id] = dataset
        return dataset

    async def get_reference_dataset(self, model_id: str) -> ReferenceDataset | None:
        """Get reference dataset by model ID."""
        return self._reference_datasets.get(model_id)

    async def get_reference_dataset_by_id(
        self, dataset_id: str
    ) -> ReferenceDataset | None:
        """Get reference dataset by ID."""
        for dataset in self._reference_datasets.values():
            if dataset.id == dataset_id:
                return dataset
        return None

    async def list_reference_datasets(
        self,
        model_id: str,
        limit: int = 10,
    ) -> list[ReferenceDataset]:
        """List reference datasets."""
        return [
            d
            for d in self._reference_datasets.values()
            if d.model_id == model_id
        ][:limit]

    async def save_drift_report(self, report: DriftReport) -> DriftReport:
        """Save drift report."""
        self._drift_reports.append(report)
        return report

    async def get_drift_report(self, report_id: str) -> DriftReport | None:
        """Get drift report by ID."""
        for report in self._drift_reports:
            if report.id == report_id:
                return report
        return None

    async def get_latest_drift_report(self, model_id: str) -> DriftReport | None:
        """Get latest drift report."""
        model_reports = [r for r in self._drift_reports if r.model_id == model_id]
        if not model_reports:
            return None
        return max(model_reports, key=lambda r: r.timestamp)

    async def list_drift_reports(
        self,
        model_id: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[DriftReport], int]:
        """List drift reports."""
        filtered = [r for r in self._drift_reports if r.model_id == model_id]
        if start_time:
            filtered = [r for r in filtered if r.timestamp >= start_time]
        if end_time:
            filtered = [r for r in filtered if r.timestamp < end_time]
        return filtered[offset : offset + limit], len(filtered)

    async def save_alert(self, alert: Alert) -> Alert:
        """Save alert."""
        self._alerts.append(alert)
        return alert

    async def get_alert(self, alert_id: str) -> Alert | None:
        """Get alert by ID."""
        for alert in self._alerts:
            if alert.id == alert_id:
                return alert
        return None

    async def list_alerts(
        self,
        model_id: str | None = None,
        acknowledged: bool | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[Alert], int]:
        """List alerts."""
        filtered = self._alerts.copy()
        if model_id:
            filtered = [a for a in filtered if a.model_id == model_id]
        if acknowledged is not None:
            filtered = [a for a in filtered if a.acknowledged == acknowledged]
        if start_time:
            filtered = [a for a in filtered if a.timestamp >= start_time]
        if end_time:
            filtered = [a for a in filtered if a.timestamp < end_time]
        return filtered[offset : offset + limit], len(filtered)

    async def update_alert(self, alert: Alert) -> Alert:
        """Update alert."""
        for i, a in enumerate(self._alerts):
            if a.id == alert.id:
                self._alerts[i] = alert
                return alert
        return alert

    async def get_recent_alert_count(
        self,
        model_id: str,
        window_minutes: int,
    ) -> int:
        """Get recent alert count."""
        cutoff = datetime.utcnow()
        return len(
            [
                a
                for a in self._alerts
                if a.model_id == model_id
                and (cutoff - a.timestamp).total_seconds() < window_minutes * 60
            ]
        )


@pytest.fixture
def storage() -> ConcreteStorage:
    """Create a concrete storage for testing."""
    return ConcreteStorage()


@pytest.fixture
def sample_model() -> ModelConfig:
    """Create a sample model config."""
    return ModelConfig(
        name="test_model",
        features=[
            Feature(name="age", data_type=DataType.NUMERIC),
            Feature(name="category", data_type=DataType.CATEGORICAL),
        ],
    )


@pytest.fixture
def sample_prediction() -> Prediction:
    """Create a sample prediction."""
    return Prediction(
        model_id="model-123",
        features={"age": 30, "category": "A"},
        prediction=1,
        probability=0.85,
    )


@pytest.fixture
def sample_drift_result() -> DriftResult:
    """Create a sample drift result."""
    return DriftResult(
        feature_name="age",
        detector_type="ks_test",
        statistic=0.15,
        drift_score=0.15,
        status=DriftStatus.WARNING,
        threshold_warning=0.1,
        threshold_critical=0.2,
    )


class TestStorageAbstract:
    """Tests for Storage abstract class structure."""

    def test_is_abstract_class(self) -> None:
        """Test that Storage is an abstract base class."""
        assert issubclass(Storage, ABC)

    def test_cannot_instantiate_directly(self) -> None:
        """Test that Storage cannot be instantiated directly."""
        with pytest.raises(TypeError):
            Storage()  # type: ignore

    def test_initialize_is_abstract(self) -> None:
        """Test that initialize method is abstract."""
        assert hasattr(Storage.initialize, "__isabstractmethod__")
        assert Storage.initialize.__isabstractmethod__ is True

    def test_close_is_abstract(self) -> None:
        """Test that close method is abstract."""
        assert hasattr(Storage.close, "__isabstractmethod__")
        assert Storage.close.__isabstractmethod__ is True

    def test_save_model_is_abstract(self) -> None:
        """Test that save_model method is abstract."""
        assert hasattr(Storage.save_model, "__isabstractmethod__")
        assert Storage.save_model.__isabstractmethod__ is True

    def test_get_model_is_abstract(self) -> None:
        """Test that get_model method is abstract."""
        assert hasattr(Storage.get_model, "__isabstractmethod__")
        assert Storage.get_model.__isabstractmethod__ is True

    def test_save_prediction_is_abstract(self) -> None:
        """Test that save_prediction method is abstract."""
        assert hasattr(Storage.save_prediction, "__isabstractmethod__")
        assert Storage.save_prediction.__isabstractmethod__ is True

    def test_save_alert_is_abstract(self) -> None:
        """Test that save_alert method is abstract."""
        assert hasattr(Storage.save_alert, "__isabstractmethod__")
        assert Storage.save_alert.__isabstractmethod__ is True


class TestStorageAsyncContextManager:
    """Tests for async context manager support."""

    @pytest.mark.asyncio
    async def test_async_context_manager_entry(self, storage: ConcreteStorage) -> None:
        """Test async context manager entry calls initialize."""
        async with storage as s:
            assert s.initialized is True
            assert s is storage

    @pytest.mark.asyncio
    async def test_async_context_manager_exit(self, storage: ConcreteStorage) -> None:
        """Test async context manager exit calls close."""
        async with storage:
            pass
        assert storage.closed is True

    @pytest.mark.asyncio
    async def test_context_manager_returns_self(self, storage: ConcreteStorage) -> None:
        """Test that context manager returns the storage instance."""
        async with storage as s:
            assert isinstance(s, Storage)


class TestStorageModelOperations:
    """Tests for model CRUD operations."""

    @pytest.mark.asyncio
    async def test_save_and_get_model(
        self, storage: ConcreteStorage, sample_model: ModelConfig
    ) -> None:
        """Test saving and retrieving a model."""
        saved = await storage.save_model(sample_model)
        retrieved = await storage.get_model(saved.id)

        assert retrieved is not None
        assert retrieved.id == saved.id
        assert retrieved.name == sample_model.name

    @pytest.mark.asyncio
    async def test_get_model_by_name(
        self, storage: ConcreteStorage, sample_model: ModelConfig
    ) -> None:
        """Test retrieving a model by name."""
        await storage.save_model(sample_model)
        retrieved = await storage.get_model_by_name("test_model")

        assert retrieved is not None
        assert retrieved.name == "test_model"

    @pytest.mark.asyncio
    async def test_get_nonexistent_model(self, storage: ConcreteStorage) -> None:
        """Test retrieving a nonexistent model."""
        result = await storage.get_model("nonexistent")
        assert result is None

    @pytest.mark.asyncio
    async def test_list_models(
        self, storage: ConcreteStorage, sample_model: ModelConfig
    ) -> None:
        """Test listing models."""
        await storage.save_model(sample_model)
        models, total = await storage.list_models()

        assert len(models) == 1
        assert total == 1

    @pytest.mark.asyncio
    async def test_delete_model(
        self, storage: ConcreteStorage, sample_model: ModelConfig
    ) -> None:
        """Test deleting a model."""
        saved = await storage.save_model(sample_model)
        result = await storage.delete_model(saved.id)

        assert result is True
        assert await storage.get_model(saved.id) is None

    @pytest.mark.asyncio
    async def test_delete_nonexistent_model(self, storage: ConcreteStorage) -> None:
        """Test deleting a nonexistent model."""
        result = await storage.delete_model("nonexistent")
        assert result is False

    @pytest.mark.asyncio
    async def test_update_model(
        self, storage: ConcreteStorage, sample_model: ModelConfig
    ) -> None:
        """Test updating a model."""
        saved = await storage.save_model(sample_model)
        saved.description = "Updated description"
        updated = await storage.update_model(saved)

        assert updated.description == "Updated description"


class TestStoragePredictionOperations:
    """Tests for prediction operations."""

    @pytest.mark.asyncio
    async def test_save_prediction(
        self, storage: ConcreteStorage, sample_prediction: Prediction
    ) -> None:
        """Test saving a prediction."""
        saved = await storage.save_prediction(sample_prediction)
        assert saved.id is not None

    @pytest.mark.asyncio
    async def test_save_predictions_batch(
        self, storage: ConcreteStorage
    ) -> None:
        """Test saving predictions in batch."""
        predictions = [
            Prediction(model_id="model-1", features={"x": 1}, prediction=0),
            Prediction(model_id="model-1", features={"x": 2}, prediction=1),
            Prediction(model_id="model-1", features={"x": 3}, prediction=0),
        ]
        saved = await storage.save_predictions_batch(predictions)

        assert len(saved) == 3

    @pytest.mark.asyncio
    async def test_get_predictions(
        self, storage: ConcreteStorage, sample_prediction: Prediction
    ) -> None:
        """Test retrieving predictions."""
        await storage.save_prediction(sample_prediction)
        predictions, total = await storage.get_predictions(sample_prediction.model_id)

        assert len(predictions) == 1
        assert total == 1

    @pytest.mark.asyncio
    async def test_get_prediction_count(
        self, storage: ConcreteStorage, sample_prediction: Prediction
    ) -> None:
        """Test getting prediction count."""
        await storage.save_prediction(sample_prediction)
        count = await storage.get_prediction_count(sample_prediction.model_id)

        assert count == 1

    @pytest.mark.asyncio
    async def test_delete_predictions(
        self, storage: ConcreteStorage, sample_prediction: Prediction
    ) -> None:
        """Test deleting predictions."""
        await storage.save_prediction(sample_prediction)
        deleted = await storage.delete_predictions(sample_prediction.model_id)

        assert deleted == 1
        count = await storage.get_prediction_count(sample_prediction.model_id)
        assert count == 0


class TestStorageReferenceDatasetOperations:
    """Tests for reference dataset operations."""

    @pytest.mark.asyncio
    async def test_save_reference_dataset(self, storage: ConcreteStorage) -> None:
        """Test saving a reference dataset."""
        dataset = ReferenceDataset(
            model_id="model-123",
            n_samples=1000,
            feature_statistics={
                "age": {"mean": 35.0, "std": 10.0},
            },
        )
        saved = await storage.save_reference_dataset(dataset)

        assert saved.id is not None

    @pytest.mark.asyncio
    async def test_get_reference_dataset(self, storage: ConcreteStorage) -> None:
        """Test retrieving a reference dataset."""
        dataset = ReferenceDataset(
            model_id="model-123",
            n_samples=1000,
            feature_statistics={},
        )
        await storage.save_reference_dataset(dataset)
        retrieved = await storage.get_reference_dataset("model-123")

        assert retrieved is not None
        assert retrieved.model_id == "model-123"

    @pytest.mark.asyncio
    async def test_get_reference_dataset_by_id(self, storage: ConcreteStorage) -> None:
        """Test retrieving a reference dataset by ID."""
        dataset = ReferenceDataset(
            model_id="model-123",
            n_samples=1000,
            feature_statistics={},
        )
        saved = await storage.save_reference_dataset(dataset)
        retrieved = await storage.get_reference_dataset_by_id(saved.id)

        assert retrieved is not None
        assert retrieved.id == saved.id

    @pytest.mark.asyncio
    async def test_list_reference_datasets(self, storage: ConcreteStorage) -> None:
        """Test listing reference datasets."""
        dataset = ReferenceDataset(
            model_id="model-123",
            n_samples=1000,
            feature_statistics={},
        )
        await storage.save_reference_dataset(dataset)
        datasets = await storage.list_reference_datasets("model-123")

        assert len(datasets) == 1


class TestStorageDriftReportOperations:
    """Tests for drift report operations."""

    @pytest.mark.asyncio
    async def test_save_drift_report(
        self, storage: ConcreteStorage, sample_drift_result: DriftResult
    ) -> None:
        """Test saving a drift report."""
        report = DriftReport(
            model_id="model-123",
            reference_start=datetime(2024, 1, 1),
            reference_end=datetime(2024, 1, 7),
            current_start=datetime(2024, 1, 8),
            current_end=datetime(2024, 1, 14),
            n_reference=1000,
            n_current=500,
            feature_results=[sample_drift_result],
            overall_status=DriftStatus.WARNING,
            overall_score=0.15,
        )
        saved = await storage.save_drift_report(report)

        assert saved.id is not None

    @pytest.mark.asyncio
    async def test_get_drift_report(
        self, storage: ConcreteStorage, sample_drift_result: DriftResult
    ) -> None:
        """Test retrieving a drift report."""
        report = DriftReport(
            model_id="model-123",
            reference_start=datetime(2024, 1, 1),
            reference_end=datetime(2024, 1, 7),
            current_start=datetime(2024, 1, 8),
            current_end=datetime(2024, 1, 14),
            n_reference=1000,
            n_current=500,
            feature_results=[sample_drift_result],
            overall_status=DriftStatus.WARNING,
            overall_score=0.15,
        )
        saved = await storage.save_drift_report(report)
        retrieved = await storage.get_drift_report(saved.id)

        assert retrieved is not None
        assert retrieved.id == saved.id

    @pytest.mark.asyncio
    async def test_get_latest_drift_report(
        self, storage: ConcreteStorage, sample_drift_result: DriftResult
    ) -> None:
        """Test retrieving the latest drift report."""
        report = DriftReport(
            model_id="model-123",
            reference_start=datetime(2024, 1, 1),
            reference_end=datetime(2024, 1, 7),
            current_start=datetime(2024, 1, 8),
            current_end=datetime(2024, 1, 14),
            n_reference=1000,
            n_current=500,
            feature_results=[sample_drift_result],
            overall_status=DriftStatus.WARNING,
            overall_score=0.15,
        )
        await storage.save_drift_report(report)
        latest = await storage.get_latest_drift_report("model-123")

        assert latest is not None
        assert latest.model_id == "model-123"

    @pytest.mark.asyncio
    async def test_list_drift_reports(
        self, storage: ConcreteStorage, sample_drift_result: DriftResult
    ) -> None:
        """Test listing drift reports."""
        report = DriftReport(
            model_id="model-123",
            reference_start=datetime(2024, 1, 1),
            reference_end=datetime(2024, 1, 7),
            current_start=datetime(2024, 1, 8),
            current_end=datetime(2024, 1, 14),
            n_reference=1000,
            n_current=500,
            feature_results=[sample_drift_result],
            overall_status=DriftStatus.WARNING,
            overall_score=0.15,
        )
        await storage.save_drift_report(report)
        reports, total = await storage.list_drift_reports("model-123")

        assert len(reports) == 1
        assert total == 1


class TestStorageAlertOperations:
    """Tests for alert operations."""

    @pytest.mark.asyncio
    async def test_save_alert(self, storage: ConcreteStorage) -> None:
        """Test saving an alert."""
        alert = Alert(
            model_id="model-123",
            severity=AlertSeverity.WARNING,
            title="Drift Alert",
            message="Feature 'age' has drifted",
        )
        saved = await storage.save_alert(alert)

        assert saved.id is not None

    @pytest.mark.asyncio
    async def test_get_alert(self, storage: ConcreteStorage) -> None:
        """Test retrieving an alert."""
        alert = Alert(
            model_id="model-123",
            severity=AlertSeverity.WARNING,
            title="Drift Alert",
            message="Test message",
        )
        saved = await storage.save_alert(alert)
        retrieved = await storage.get_alert(saved.id)

        assert retrieved is not None
        assert retrieved.id == saved.id

    @pytest.mark.asyncio
    async def test_list_alerts(self, storage: ConcreteStorage) -> None:
        """Test listing alerts."""
        alert = Alert(
            model_id="model-123",
            severity=AlertSeverity.WARNING,
            title="Drift Alert",
            message="Test message",
        )
        await storage.save_alert(alert)
        alerts, total = await storage.list_alerts(model_id="model-123")

        assert len(alerts) == 1
        assert total == 1

    @pytest.mark.asyncio
    async def test_list_alerts_filter_by_acknowledged(
        self, storage: ConcreteStorage
    ) -> None:
        """Test filtering alerts by acknowledged status."""
        alert1 = Alert(
            model_id="model-123",
            severity=AlertSeverity.WARNING,
            title="Alert 1",
            message="Message 1",
            acknowledged=False,
        )
        alert2 = Alert(
            model_id="model-123",
            severity=AlertSeverity.WARNING,
            title="Alert 2",
            message="Message 2",
            acknowledged=True,
        )
        await storage.save_alert(alert1)
        await storage.save_alert(alert2)

        unacked, _ = await storage.list_alerts(
            model_id="model-123", acknowledged=False
        )
        acked, _ = await storage.list_alerts(model_id="model-123", acknowledged=True)

        assert len(unacked) == 1
        assert len(acked) == 1

    @pytest.mark.asyncio
    async def test_update_alert(self, storage: ConcreteStorage) -> None:
        """Test updating an alert."""
        alert = Alert(
            model_id="model-123",
            severity=AlertSeverity.WARNING,
            title="Drift Alert",
            message="Test message",
            acknowledged=False,
        )
        saved = await storage.save_alert(alert)
        saved.acknowledged = True
        updated = await storage.update_alert(saved)

        assert updated.acknowledged is True

    @pytest.mark.asyncio
    async def test_get_recent_alert_count(self, storage: ConcreteStorage) -> None:
        """Test getting recent alert count."""
        alert = Alert(
            model_id="model-123",
            severity=AlertSeverity.WARNING,
            title="Recent Alert",
            message="Test message",
        )
        await storage.save_alert(alert)
        count = await storage.get_recent_alert_count("model-123", window_minutes=60)

        assert count == 1


class TestStorageInheritance:
    """Tests for proper inheritance behavior."""

    def test_concrete_class_is_valid(self) -> None:
        """Test that concrete implementation can be instantiated."""
        storage = ConcreteStorage()
        assert isinstance(storage, Storage)

    def test_all_abstract_methods_implemented(self) -> None:
        """Test that all abstract methods are implemented."""
        storage = ConcreteStorage()

        # Model operations
        assert callable(storage.save_model)
        assert callable(storage.get_model)
        assert callable(storage.get_model_by_name)
        assert callable(storage.list_models)
        assert callable(storage.delete_model)
        assert callable(storage.update_model)

        # Prediction operations
        assert callable(storage.save_prediction)
        assert callable(storage.save_predictions_batch)
        assert callable(storage.get_predictions)
        assert callable(storage.get_prediction_count)
        assert callable(storage.delete_predictions)

        # Reference dataset operations
        assert callable(storage.save_reference_dataset)
        assert callable(storage.get_reference_dataset)
        assert callable(storage.get_reference_dataset_by_id)
        assert callable(storage.list_reference_datasets)

        # Drift report operations
        assert callable(storage.save_drift_report)
        assert callable(storage.get_drift_report)
        assert callable(storage.get_latest_drift_report)
        assert callable(storage.list_drift_reports)

        # Alert operations
        assert callable(storage.save_alert)
        assert callable(storage.get_alert)
        assert callable(storage.list_alerts)
        assert callable(storage.update_alert)
        assert callable(storage.get_recent_alert_count)

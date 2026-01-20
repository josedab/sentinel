"""Tests for API route handlers."""

from datetime import datetime, timedelta
from typing import Any, AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from httpx import AsyncClient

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


@pytest.fixture
def sample_model() -> ModelConfig:
    """Create a sample model configuration."""
    return ModelConfig(
        id="model-123",
        name="test-model",
        version="1.0.0",
        description="Test model",
        features=[
            Feature(name="age", data_type=DataType.NUMERIC),
            Feature(name="income", data_type=DataType.NUMERIC),
        ],
        prediction_type="classification",
        min_samples_for_drift=10,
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
            "age": {"mean": 35, "std": 10, "min": 18, "max": 80},
            "income": {"mean": 50000, "std": 20000},
        },
    )


@pytest.fixture
def sample_drift_report(sample_model: ModelConfig) -> DriftReport:
    """Create a sample drift report."""
    now = datetime.utcnow()
    return DriftReport(
        id="report-456",
        model_id=sample_model.id,
        reference_start=now - timedelta(days=7),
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
        id="alert-789",
        model_id=sample_model.id,
        severity=AlertSeverity.WARNING,
        title="Drift Detected",
        message="Significant drift detected",
    )


@pytest_asyncio.fixture
async def memory_storage() -> AsyncGenerator[MemoryStorage, None]:
    """Create memory storage for tests."""
    storage = MemoryStorage()
    await storage.initialize()
    yield storage
    await storage.close()


class TestModelRoutes:
    """Tests for model management routes."""

    @pytest.mark.asyncio
    async def test_create_model_success(self, memory_storage: MemoryStorage) -> None:
        """Test successful model creation."""
        from sentinel.api.routes.models import create_model, ModelCreateRequest

        request = ModelCreateRequest(
            name="new-model",
            version="1.0.0",
            description="A new model",
            features=[Feature(name="age", data_type=DataType.NUMERIC)],
        )

        result = await create_model(request, memory_storage)

        assert result.name == "new-model"
        assert result.version == "1.0.0"
        assert len(result.features) == 1
        assert result.id is not None

    @pytest.mark.asyncio
    async def test_create_model_duplicate_name_fails(
        self, memory_storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test that creating a model with duplicate name fails."""
        from sentinel.api.routes.models import create_model, ModelCreateRequest

        # First, save the existing model
        await memory_storage.save_model(sample_model)

        request = ModelCreateRequest(
            name=sample_model.name,  # Same name
            version="2.0.0",
        )

        with pytest.raises(HTTPException) as exc_info:
            await create_model(request, memory_storage)

        assert exc_info.value.status_code == 409

    @pytest.mark.asyncio
    async def test_list_models_empty(self, memory_storage: MemoryStorage) -> None:
        """Test listing models when none exist."""
        from sentinel.api.routes.models import list_models

        result = await list_models(memory_storage, page=1, page_size=50)

        assert result.items == []
        assert result.total == 0
        assert result.has_more is False

    @pytest.mark.asyncio
    async def test_list_models_with_data(
        self, memory_storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test listing models with data."""
        from sentinel.api.routes.models import list_models

        await memory_storage.save_model(sample_model)

        result = await list_models(memory_storage, page=1, page_size=50)

        assert len(result.items) == 1
        assert result.total == 1
        assert result.items[0]["name"] == sample_model.name

    @pytest.mark.asyncio
    async def test_list_models_pagination(self, memory_storage: MemoryStorage) -> None:
        """Test model listing pagination."""
        from sentinel.api.routes.models import list_models

        # Create multiple models
        for i in range(5):
            model = ModelConfig(name=f"model-{i}")
            await memory_storage.save_model(model)

        # Page 1
        result = await list_models(memory_storage, page=1, page_size=2)
        assert len(result.items) == 2
        assert result.total == 5
        assert result.has_more is True

        # Page 3 (last page)
        result = await list_models(memory_storage, page=3, page_size=2)
        assert len(result.items) == 1
        assert result.has_more is False

    @pytest.mark.asyncio
    async def test_get_model_success(
        self, memory_storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test getting a model by ID."""
        from sentinel.api.routes.models import get_model

        await memory_storage.save_model(sample_model)

        result = await get_model(sample_model.id, memory_storage)

        assert result.id == sample_model.id
        assert result.name == sample_model.name

    @pytest.mark.asyncio
    async def test_get_model_not_found(self, memory_storage: MemoryStorage) -> None:
        """Test getting a nonexistent model."""
        from sentinel.api.routes.models import get_model

        with pytest.raises(HTTPException) as exc_info:
            await get_model("nonexistent-id", memory_storage)

        assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_update_model_success(
        self, memory_storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test updating a model."""
        from sentinel.api.routes.models import update_model, ModelUpdateRequest

        await memory_storage.save_model(sample_model)

        request = ModelUpdateRequest(
            description="Updated description",
            warning_threshold=0.15,
        )

        result = await update_model(sample_model.id, request, memory_storage)

        assert result.description == "Updated description"
        assert result.warning_threshold == 0.15

    @pytest.mark.asyncio
    async def test_update_model_not_found(self, memory_storage: MemoryStorage) -> None:
        """Test updating a nonexistent model."""
        from sentinel.api.routes.models import update_model, ModelUpdateRequest

        request = ModelUpdateRequest(description="Updated")

        with pytest.raises(HTTPException) as exc_info:
            await update_model("nonexistent-id", request, memory_storage)

        assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_model_success(
        self, memory_storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test deleting a model."""
        from sentinel.api.routes.models import delete_model

        await memory_storage.save_model(sample_model)

        # Should not raise
        await delete_model(sample_model.id, memory_storage)

        # Verify model is deleted
        model = await memory_storage.get_model(sample_model.id)
        assert model is None

    @pytest.mark.asyncio
    async def test_delete_model_not_found(self, memory_storage: MemoryStorage) -> None:
        """Test deleting a nonexistent model."""
        from sentinel.api.routes.models import delete_model

        with pytest.raises(HTTPException) as exc_info:
            await delete_model("nonexistent-id", memory_storage)

        assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_set_reference_data_success(
        self, memory_storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test setting reference data."""
        from sentinel.api.routes.models import set_reference_data, ReferenceDataRequest

        await memory_storage.save_model(sample_model)

        request = ReferenceDataRequest(
            feature_statistics={"age": {"mean": 35, "std": 10}},
            n_samples=1000,
        )

        result = await set_reference_data(sample_model.id, request, memory_storage)

        assert result.model_id == sample_model.id
        assert result.n_samples == 1000

    @pytest.mark.asyncio
    async def test_set_reference_data_model_not_found(
        self, memory_storage: MemoryStorage
    ) -> None:
        """Test setting reference data for nonexistent model."""
        from sentinel.api.routes.models import set_reference_data, ReferenceDataRequest

        request = ReferenceDataRequest(
            feature_statistics={},
            n_samples=100,
        )

        with pytest.raises(HTTPException) as exc_info:
            await set_reference_data("nonexistent-id", request, memory_storage)

        assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_get_reference_data_success(
        self,
        memory_storage: MemoryStorage,
        sample_model: ModelConfig,
        sample_reference_dataset: ReferenceDataset,
    ) -> None:
        """Test getting reference data."""
        from sentinel.api.routes.models import get_reference_data

        await memory_storage.save_model(sample_model)
        await memory_storage.save_reference_dataset(sample_reference_dataset)

        result = await get_reference_data(sample_model.id, memory_storage)

        assert result.model_id == sample_model.id
        assert result.n_samples == 1000

    @pytest.mark.asyncio
    async def test_get_reference_data_not_found(
        self, memory_storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test getting reference data when none exists."""
        from sentinel.api.routes.models import get_reference_data

        await memory_storage.save_model(sample_model)

        with pytest.raises(HTTPException) as exc_info:
            await get_reference_data(sample_model.id, memory_storage)

        assert exc_info.value.status_code == 404


class TestPredictionRoutes:
    """Tests for prediction routes."""

    @pytest.mark.asyncio
    async def test_log_prediction_success(
        self, memory_storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test logging a prediction successfully."""
        from sentinel.api.routes.predictions import log_prediction, PredictionRequest

        await memory_storage.save_model(sample_model)

        request = PredictionRequest(
            model_id=sample_model.id,
            features={"age": 30, "income": 50000},
            prediction=1,
        )

        result = await log_prediction(request, memory_storage)

        assert result.model_id == sample_model.id
        assert result.id is not None

    @pytest.mark.asyncio
    async def test_log_prediction_model_not_found(
        self, memory_storage: MemoryStorage
    ) -> None:
        """Test logging a prediction for nonexistent model."""
        from sentinel.api.routes.predictions import log_prediction, PredictionRequest

        request = PredictionRequest(
            model_id="nonexistent-id",
            features={"age": 30},
            prediction=1,
        )

        with pytest.raises(HTTPException) as exc_info:
            await log_prediction(request, memory_storage)

        assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_log_predictions_batch_success(
        self, memory_storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test logging batch predictions."""
        from sentinel.api.routes.predictions import (
            log_predictions_batch,
            BatchPredictionRequest,
            PredictionRequest,
        )

        await memory_storage.save_model(sample_model)

        predictions = [
            PredictionRequest(
                model_id=sample_model.id,
                features={"age": 25 + i, "income": 40000 + i * 1000},
                prediction=i % 2,
            )
            for i in range(5)
        ]

        request = BatchPredictionRequest(predictions=predictions)

        result = await log_predictions_batch(request, memory_storage)

        assert result.count == 5
        assert len(result.predictions) == 5

    @pytest.mark.asyncio
    async def test_log_predictions_batch_empty(
        self, memory_storage: MemoryStorage
    ) -> None:
        """Test logging empty batch."""
        from sentinel.api.routes.predictions import (
            log_predictions_batch,
            BatchPredictionRequest,
        )

        request = BatchPredictionRequest(predictions=[])

        with pytest.raises(HTTPException) as exc_info:
            await log_predictions_batch(request, memory_storage)

        assert exc_info.value.status_code == 400

class TestDriftRoutes:
    """Tests for drift routes."""

    @pytest.mark.asyncio
    async def test_get_drift_status_success(
        self,
        memory_storage: MemoryStorage,
        sample_model: ModelConfig,
        sample_drift_report: DriftReport,
    ) -> None:
        """Test getting drift status."""
        from sentinel.api.routes.drift import get_drift_status

        await memory_storage.save_model(sample_model)
        await memory_storage.save_drift_report(sample_drift_report)

        result = await get_drift_status(sample_model.id, memory_storage)

        assert result.model_id == sample_model.id
        assert result.status == DriftStatus.NO_DRIFT
        assert result.overall_score == 0.05

    @pytest.mark.asyncio
    async def test_get_drift_status_no_reports(
        self, memory_storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test getting drift status when no reports exist."""
        from sentinel.api.routes.drift import get_drift_status

        await memory_storage.save_model(sample_model)

        result = await get_drift_status(sample_model.id, memory_storage)

        assert result.status == DriftStatus.UNKNOWN
        assert result.overall_score == 0.0
        assert result.last_check is None

    @pytest.mark.asyncio
    async def test_get_drift_status_model_not_found(
        self, memory_storage: MemoryStorage
    ) -> None:
        """Test getting drift status for nonexistent model."""
        from sentinel.api.routes.drift import get_drift_status

        with pytest.raises(HTTPException) as exc_info:
            await get_drift_status("nonexistent-id", memory_storage)

        assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_get_drift_report_success(
        self,
        memory_storage: MemoryStorage,
        sample_model: ModelConfig,
        sample_drift_report: DriftReport,
    ) -> None:
        """Test getting a specific drift report."""
        from sentinel.api.routes.drift import get_drift_report

        await memory_storage.save_model(sample_model)
        await memory_storage.save_drift_report(sample_drift_report)

        result = await get_drift_report(
            sample_model.id, sample_drift_report.id, memory_storage
        )

        assert result.id == sample_drift_report.id

    @pytest.mark.asyncio
    async def test_get_drift_report_not_found(
        self, memory_storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test getting nonexistent drift report."""
        from sentinel.api.routes.drift import get_drift_report

        await memory_storage.save_model(sample_model)

        with pytest.raises(HTTPException) as exc_info:
            await get_drift_report(sample_model.id, "nonexistent-id", memory_storage)

        assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_get_feature_drift_success(
        self,
        memory_storage: MemoryStorage,
        sample_model: ModelConfig,
        sample_drift_report: DriftReport,
    ) -> None:
        """Test getting feature drift results."""
        from sentinel.api.routes.drift import get_feature_drift

        await memory_storage.save_model(sample_model)
        await memory_storage.save_drift_report(sample_drift_report)

        result = await get_feature_drift(sample_model.id, memory_storage)

        assert len(result) == 1
        assert result[0].feature_name == "age"

    @pytest.mark.asyncio
    async def test_get_feature_drift_no_reports(
        self, memory_storage: MemoryStorage, sample_model: ModelConfig
    ) -> None:
        """Test getting feature drift when no reports exist."""
        from sentinel.api.routes.drift import get_feature_drift

        await memory_storage.save_model(sample_model)

        result = await get_feature_drift(sample_model.id, memory_storage)

        assert result == []


class TestAlertRoutes:
    """Tests for alert routes."""

    @pytest.mark.asyncio
    async def test_get_alert_success(
        self, memory_storage: MemoryStorage, sample_alert: Alert
    ) -> None:
        """Test getting a specific alert."""
        from sentinel.api.routes.alerts import get_alert

        await memory_storage.save_alert(sample_alert)

        result = await get_alert(sample_alert.id, memory_storage)

        assert result.id == sample_alert.id

    @pytest.mark.asyncio
    async def test_get_alert_not_found(self, memory_storage: MemoryStorage) -> None:
        """Test getting nonexistent alert."""
        from sentinel.api.routes.alerts import get_alert

        with pytest.raises(HTTPException) as exc_info:
            await get_alert("nonexistent-id", memory_storage)

        assert exc_info.value.status_code == 404

    @pytest.mark.asyncio
    async def test_acknowledge_alert_success(
        self, memory_storage: MemoryStorage, sample_alert: Alert
    ) -> None:
        """Test acknowledging an alert."""
        from sentinel.api.routes.alerts import acknowledge_alert, AcknowledgeRequest

        await memory_storage.save_alert(sample_alert)

        request = AcknowledgeRequest(acknowledged_by="admin")

        result = await acknowledge_alert(sample_alert.id, request, memory_storage)

        assert result.acknowledged is True
        assert result.acknowledged_by == "admin"

    @pytest.mark.asyncio
    async def test_acknowledge_alert_already_acknowledged(
        self, memory_storage: MemoryStorage
    ) -> None:
        """Test acknowledging an already acknowledged alert."""
        from sentinel.api.routes.alerts import acknowledge_alert, AcknowledgeRequest

        alert = Alert(
            model_id="model-123",
            severity=AlertSeverity.INFO,
            title="Test",
            message="Test",
            acknowledged=True,
        )
        await memory_storage.save_alert(alert)

        request = AcknowledgeRequest()

        with pytest.raises(HTTPException) as exc_info:
            await acknowledge_alert(alert.id, request, memory_storage)

        assert exc_info.value.status_code == 400

class TestDependencies:
    """Tests for API dependencies."""

    @pytest.mark.asyncio
    async def test_get_storage_creates_instance(self) -> None:
        """Test that get_storage creates a storage instance."""
        from sentinel.api.dependencies import get_storage, _storage, cleanup

        # Reset global state
        import sentinel.api.dependencies as deps

        original_storage = deps._storage
        deps._storage = None

        with patch("sentinel.api.dependencies.get_config") as mock_config:
            mock_cfg = MagicMock()
            mock_cfg.storage.sqlite_path = ":memory:"
            mock_cfg.storage.sqlite_wal_mode = False
            mock_config.return_value = mock_cfg

            async for storage in get_storage():
                assert storage is not None

        # Cleanup
        await cleanup()
        deps._storage = original_storage

    @pytest.mark.asyncio
    async def test_verify_api_key_valid(self) -> None:
        """Test API key verification with valid key."""
        from sentinel.api.dependencies import verify_api_key

        mock_config = MagicMock()
        mock_config.api.api_key = "secret-key"

        # Should not raise
        await verify_api_key(x_api_key="secret-key", config=mock_config)

    @pytest.mark.asyncio
    async def test_verify_api_key_invalid(self) -> None:
        """Test API key verification with invalid key."""
        from sentinel.api.dependencies import verify_api_key

        mock_config = MagicMock()
        mock_config.api.api_key = "secret-key"

        with pytest.raises(HTTPException) as exc_info:
            await verify_api_key(x_api_key="wrong-key", config=mock_config)

        assert exc_info.value.status_code == 401

    @pytest.mark.asyncio
    async def test_verify_api_key_no_key_required(self) -> None:
        """Test API key verification when no key is configured."""
        from sentinel.api.dependencies import verify_api_key

        mock_config = MagicMock()
        mock_config.api.api_key = None

        # Should not raise when no key is configured
        await verify_api_key(x_api_key=None, config=mock_config)

    def test_get_sentinel_config(self) -> None:
        """Test getting Sentinel configuration."""
        from sentinel.api.dependencies import get_sentinel_config

        with patch("sentinel.api.dependencies.get_config") as mock_get_config:
            mock_config = MagicMock()
            mock_get_config.return_value = mock_config

            result = get_sentinel_config()

            assert result == mock_config

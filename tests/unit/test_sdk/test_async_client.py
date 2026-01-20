"""Tests for AsyncSentinelClient."""

from datetime import datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from sentinel.core.models import Alert, DriftReport, Feature, ModelConfig, Prediction
from sentinel.core.types import DataType, DriftStatus
from sentinel.exceptions import APIError, ConnectionError as SentinelConnectionError
from sentinel.sdk.async_client import AsyncSentinelClient


@pytest.fixture
def mock_response() -> MagicMock:
    """Create a mock HTTP response."""
    response = MagicMock(spec=httpx.Response)
    response.status_code = 200
    response.json.return_value = {}
    response.raise_for_status = MagicMock()
    return response


@pytest.fixture
def sample_model_data() -> dict[str, Any]:
    """Sample model response data."""
    return {
        "id": "model-123",
        "name": "test-model",
        "version": "1.0.0",
        "description": "Test model",
        "features": [],
        "prediction_type": "classification",
        "created_at": datetime.utcnow().isoformat(),
        "updated_at": datetime.utcnow().isoformat(),
    }


class TestAsyncClientInitialization:
    """Tests for AsyncSentinelClient initialization."""

    def test_default_initialization(self) -> None:
        """Test client initializes with defaults."""
        client = AsyncSentinelClient()

        assert client.base_url == "http://localhost:8000"
        assert client.api_key is None
        assert client.timeout == 30.0

    def test_custom_base_url(self) -> None:
        """Test client with custom base URL."""
        client = AsyncSentinelClient(base_url="http://api.example.com:9000/")

        assert client.base_url == "http://api.example.com:9000"  # Trailing slash removed

    def test_with_api_key(self) -> None:
        """Test client with API key."""
        client = AsyncSentinelClient(api_key="secret-key")

        assert client.api_key == "secret-key"

    def test_custom_timeout(self) -> None:
        """Test client with custom timeout."""
        client = AsyncSentinelClient(timeout=60.0)

        assert client.timeout == 60.0


class TestAsyncClientContextManager:
    """Tests for async context manager behavior."""

    @pytest.mark.asyncio
    async def test_context_manager_entry(self) -> None:
        """Test async context manager entry."""
        async with AsyncSentinelClient() as client:
            assert isinstance(client, AsyncSentinelClient)

    @pytest.mark.asyncio
    async def test_context_manager_closes_client(self) -> None:
        """Test that context manager closes the client."""
        client = AsyncSentinelClient()
        with patch.object(client._client, "aclose", new_callable=AsyncMock) as mock_close:
            async with client:
                pass
            mock_close.assert_called_once()

    @pytest.mark.asyncio
    async def test_close_method(self) -> None:
        """Test explicit close method."""
        client = AsyncSentinelClient()
        with patch.object(client._client, "aclose", new_callable=AsyncMock) as mock_close:
            await client.close()
            mock_close.assert_called_once()


class TestAsyncClientResponseHandling:
    """Tests for response handling."""

    @pytest.mark.asyncio
    async def test_handle_response_success(self) -> None:
        """Test handling successful response."""
        client = AsyncSentinelClient()
        response = MagicMock(spec=httpx.Response)
        response.status_code = 200
        response.json.return_value = {"data": "test"}
        response.raise_for_status = MagicMock()

        result = await client._handle_response(response)

        assert result == {"data": "test"}

    @pytest.mark.asyncio
    async def test_handle_response_204_no_content(self) -> None:
        """Test handling 204 No Content response."""
        client = AsyncSentinelClient()
        response = MagicMock(spec=httpx.Response)
        response.status_code = 204
        response.raise_for_status = MagicMock()

        result = await client._handle_response(response)

        assert result == {}

    @pytest.mark.asyncio
    async def test_handle_response_http_error(self) -> None:
        """Test handling HTTP errors."""
        client = AsyncSentinelClient()
        response = MagicMock(spec=httpx.Response)
        response.status_code = 404
        response.json.return_value = {"detail": "Not found"}

        error = httpx.HTTPStatusError("Not found", request=MagicMock(), response=response)
        response.raise_for_status.side_effect = error

        with pytest.raises(APIError) as exc_info:
            await client._handle_response(response)

        assert exc_info.value.status_code == 404
        assert "Not found" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_handle_response_connection_error(self) -> None:
        """Test handling connection errors."""
        client = AsyncSentinelClient()
        response = MagicMock(spec=httpx.Response)
        response.raise_for_status.side_effect = httpx.RequestError("Connection refused")

        with pytest.raises(SentinelConnectionError):
            await client._handle_response(response)


class TestAsyncClientHealthEndpoints:
    """Tests for health check endpoints."""

    @pytest.mark.asyncio
    async def test_health_check(self) -> None:
        """Test health check endpoint."""
        client = AsyncSentinelClient()

        with patch.object(client._client, "get", new_callable=AsyncMock) as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"status": "healthy"}
            mock_response.raise_for_status = MagicMock()
            mock_get.return_value = mock_response

            result = await client.health_check()

            mock_get.assert_called_once_with("/health")
            assert result == {"status": "healthy"}

    @pytest.mark.asyncio
    async def test_readiness_check(self) -> None:
        """Test readiness check endpoint."""
        client = AsyncSentinelClient()

        with patch.object(client._client, "get", new_callable=AsyncMock) as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"ready": True}
            mock_response.raise_for_status = MagicMock()
            mock_get.return_value = mock_response

            result = await client.readiness_check()

            mock_get.assert_called_once_with("/ready")
            assert result == {"ready": True}


class TestAsyncClientModelOperations:
    """Tests for model operations."""

    @pytest.mark.asyncio
    async def test_register_model(self, sample_model_data: dict[str, Any]) -> None:
        """Test model registration."""
        client = AsyncSentinelClient()

        with patch.object(client._client, "post", new_callable=AsyncMock) as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 201
            mock_response.json.return_value = sample_model_data
            mock_response.raise_for_status = MagicMock()
            mock_post.return_value = mock_response

            result = await client.register_model(
                name="test-model",
                version="1.0.0",
                description="Test model",
            )

            mock_post.assert_called_once()
            assert isinstance(result, ModelConfig)
            assert result.name == "test-model"

    @pytest.mark.asyncio
    async def test_register_model_with_features(
        self, sample_model_data: dict[str, Any]
    ) -> None:
        """Test model registration with features."""
        client = AsyncSentinelClient()
        features = [
            Feature(name="age", data_type=DataType.NUMERIC),
            Feature(name="category", data_type=DataType.CATEGORICAL),
        ]

        with patch.object(client._client, "post", new_callable=AsyncMock) as mock_post:
            sample_model_data["features"] = [f.model_dump() for f in features]
            mock_response = MagicMock()
            mock_response.status_code = 201
            mock_response.json.return_value = sample_model_data
            mock_response.raise_for_status = MagicMock()
            mock_post.return_value = mock_response

            result = await client.register_model(
                name="test-model",
                features=features,
            )

            call_args = mock_post.call_args
            assert len(call_args[1]["json"]["features"]) == 2
            assert isinstance(result, ModelConfig)

    @pytest.mark.asyncio
    async def test_get_model(self, sample_model_data: dict[str, Any]) -> None:
        """Test getting a model by ID."""
        client = AsyncSentinelClient()

        with patch.object(client._client, "get", new_callable=AsyncMock) as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = sample_model_data
            mock_response.raise_for_status = MagicMock()
            mock_get.return_value = mock_response

            result = await client.get_model("model-123")

            mock_get.assert_called_once_with("/models/model-123")
            assert isinstance(result, ModelConfig)

    @pytest.mark.asyncio
    async def test_list_models(self, sample_model_data: dict[str, Any]) -> None:
        """Test listing models."""
        client = AsyncSentinelClient()

        with patch.object(client._client, "get", new_callable=AsyncMock) as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "items": [sample_model_data],
                "total": 1,
            }
            mock_response.raise_for_status = MagicMock()
            mock_get.return_value = mock_response

            models, total = await client.list_models(page=1, page_size=50)

            mock_get.assert_called_once()
            assert len(models) == 1
            assert total == 1
            assert isinstance(models[0], ModelConfig)

    @pytest.mark.asyncio
    async def test_delete_model(self) -> None:
        """Test deleting a model."""
        client = AsyncSentinelClient()

        with patch.object(client._client, "delete", new_callable=AsyncMock) as mock_delete:
            mock_response = MagicMock()
            mock_response.status_code = 204
            mock_response.raise_for_status = MagicMock()
            mock_delete.return_value = mock_response

            await client.delete_model("model-123")

            mock_delete.assert_called_once_with("/models/model-123")


class TestAsyncClientReferenceData:
    """Tests for reference data operations."""

    @pytest.mark.asyncio
    async def test_set_reference_data(self) -> None:
        """Test setting reference data."""
        client = AsyncSentinelClient()

        with patch.object(client._client, "post", new_callable=AsyncMock) as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 201
            mock_response.json.return_value = {
                "id": "ref-123",
                "model_id": "model-123",
                "feature_statistics": {"age": {"mean": 30}},
                "n_samples": 1000,
                "created_at": datetime.utcnow().isoformat(),
            }
            mock_response.raise_for_status = MagicMock()
            mock_post.return_value = mock_response

            result = await client.set_reference_data(
                model_id="model-123",
                feature_statistics={"age": {"mean": 30}},
                n_samples=1000,
            )

            mock_post.assert_called_once()
            assert result.n_samples == 1000

    @pytest.mark.asyncio
    async def test_get_reference_data(self) -> None:
        """Test getting reference data."""
        client = AsyncSentinelClient()

        with patch.object(client._client, "get", new_callable=AsyncMock) as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "id": "ref-123",
                "model_id": "model-123",
                "feature_statistics": {"age": {"mean": 30}},
                "n_samples": 1000,
                "created_at": datetime.utcnow().isoformat(),
            }
            mock_response.raise_for_status = MagicMock()
            mock_get.return_value = mock_response

            result = await client.get_reference_data("model-123")

            mock_get.assert_called_once_with("/models/model-123/reference")
            assert result.n_samples == 1000


class TestAsyncClientPredictions:
    """Tests for prediction operations."""

    @pytest.mark.asyncio
    async def test_log_prediction(self) -> None:
        """Test logging a single prediction."""
        client = AsyncSentinelClient()

        with patch.object(client._client, "post", new_callable=AsyncMock) as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 201
            mock_response.json.return_value = {"id": "pred-123"}
            mock_response.raise_for_status = MagicMock()
            mock_post.return_value = mock_response

            result = await client.log_prediction(
                model_id="model-123",
                features={"age": 30, "income": 50000},
                prediction=1,
            )

            mock_post.assert_called_once()
            assert result == "pred-123"

    @pytest.mark.asyncio
    async def test_log_prediction_with_timestamp(self) -> None:
        """Test logging prediction with timestamp."""
        client = AsyncSentinelClient()
        timestamp = datetime(2024, 1, 15, 10, 30, 0)

        with patch.object(client._client, "post", new_callable=AsyncMock) as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 201
            mock_response.json.return_value = {"id": "pred-123"}
            mock_response.raise_for_status = MagicMock()
            mock_post.return_value = mock_response

            await client.log_prediction(
                model_id="model-123",
                features={"age": 30},
                prediction=1,
                timestamp=timestamp,
            )

            call_args = mock_post.call_args
            assert call_args[1]["json"]["timestamp"] == timestamp.isoformat()

    @pytest.mark.asyncio
    async def test_log_predictions_batch(self) -> None:
        """Test logging batch predictions."""
        client = AsyncSentinelClient()

        predictions = [
            {"model_id": "model-123", "features": {"age": 30}, "prediction": 1},
            {"model_id": "model-123", "features": {"age": 25}, "prediction": 0},
        ]

        with patch.object(client._client, "post", new_callable=AsyncMock) as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 201
            mock_response.json.return_value = {"count": 2}
            mock_response.raise_for_status = MagicMock()
            mock_post.return_value = mock_response

            result = await client.log_predictions_batch(predictions)

            mock_post.assert_called_once()
            assert result == 2

    @pytest.mark.asyncio
    async def test_log_predictions_batch_converts_timestamps(self) -> None:
        """Test that batch logging converts datetime to ISO format."""
        client = AsyncSentinelClient()
        timestamp = datetime(2024, 1, 15)

        predictions = [
            {
                "model_id": "model-123",
                "features": {"age": 30},
                "prediction": 1,
                "timestamp": timestamp,
            },
        ]

        with patch.object(client._client, "post", new_callable=AsyncMock) as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 201
            mock_response.json.return_value = {"count": 1}
            mock_response.raise_for_status = MagicMock()
            mock_post.return_value = mock_response

            await client.log_predictions_batch(predictions)

            # Check that timestamp was converted
            assert predictions[0]["timestamp"] == timestamp.isoformat()

    @pytest.mark.asyncio
    async def test_get_predictions(self) -> None:
        """Test getting predictions."""
        client = AsyncSentinelClient()

        with patch.object(client._client, "get", new_callable=AsyncMock) as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "items": [
                    {
                        "id": "pred-123",
                        "model_id": "model-123",
                        "features": {"age": 30},
                        "prediction": 1,
                        "timestamp": datetime.utcnow().isoformat(),
                    }
                ],
                "total": 1,
            }
            mock_response.raise_for_status = MagicMock()
            mock_get.return_value = mock_response

            predictions, total = await client.get_predictions(model_id="model-123")

            assert len(predictions) == 1
            assert total == 1
            assert isinstance(predictions[0], Prediction)


class TestAsyncClientDrift:
    """Tests for drift operations."""

    @pytest.mark.asyncio
    async def test_get_drift_status(self) -> None:
        """Test getting drift status."""
        client = AsyncSentinelClient()

        with patch.object(client._client, "get", new_callable=AsyncMock) as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "status": "no_drift",
                "score": 0.05,
            }
            mock_response.raise_for_status = MagicMock()
            mock_get.return_value = mock_response

            result = await client.get_drift_status("model-123")

            mock_get.assert_called_once_with("/drift/model-123/status")
            assert result["status"] == "no_drift"

    @pytest.mark.asyncio
    async def test_trigger_drift_check(self) -> None:
        """Test triggering drift check."""
        client = AsyncSentinelClient()
        now = datetime.utcnow()

        with patch.object(client._client, "post", new_callable=AsyncMock) as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "id": "report-123",
                "model_id": "model-123",
                "overall_status": DriftStatus.NO_DRIFT.value,
                "overall_score": 0.05,
                "feature_results": [],
                "reference_start": (now - timedelta(days=7)).isoformat(),
                "reference_end": (now - timedelta(days=1)).isoformat(),
                "current_start": (now - timedelta(hours=1)).isoformat(),
                "current_end": now.isoformat(),
                "n_reference": 1000,
                "n_current": 100,
                "timestamp": now.isoformat(),
            }
            mock_response.raise_for_status = MagicMock()
            mock_post.return_value = mock_response

            result = await client.trigger_drift_check("model-123")

            mock_post.assert_called_once()
            assert isinstance(result, DriftReport)

    @pytest.mark.asyncio
    async def test_trigger_drift_check_with_time_range(self) -> None:
        """Test triggering drift check with time range."""
        client = AsyncSentinelClient()
        start_time = datetime(2024, 1, 1)
        end_time = datetime(2024, 1, 15)
        now = datetime.utcnow()

        with patch.object(client._client, "post", new_callable=AsyncMock) as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "id": "report-123",
                "model_id": "model-123",
                "overall_status": DriftStatus.NO_DRIFT.value,
                "overall_score": 0.05,
                "feature_results": [],
                "reference_start": (now - timedelta(days=7)).isoformat(),
                "reference_end": (now - timedelta(days=1)).isoformat(),
                "current_start": start_time.isoformat(),
                "current_end": end_time.isoformat(),
                "n_reference": 1000,
                "n_current": 100,
                "timestamp": now.isoformat(),
            }
            mock_response.raise_for_status = MagicMock()
            mock_post.return_value = mock_response

            await client.trigger_drift_check(
                "model-123",
                start_time=start_time,
                end_time=end_time,
            )

            call_args = mock_post.call_args
            assert call_args[1]["json"]["start_time"] == start_time.isoformat()
            assert call_args[1]["json"]["end_time"] == end_time.isoformat()

    @pytest.mark.asyncio
    async def test_get_drift_history(self) -> None:
        """Test getting drift history."""
        client = AsyncSentinelClient()
        now = datetime.utcnow()

        with patch.object(client._client, "get", new_callable=AsyncMock) as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "items": [
                    {
                        "id": "report-123",
                        "model_id": "model-123",
                        "overall_status": DriftStatus.WARNING.value,
                        "overall_score": 0.15,
                        "feature_results": [],
                        "reference_start": (now - timedelta(days=7)).isoformat(),
                        "reference_end": (now - timedelta(days=1)).isoformat(),
                        "current_start": (now - timedelta(hours=1)).isoformat(),
                        "current_end": now.isoformat(),
                        "n_reference": 1000,
                        "n_current": 100,
                        "timestamp": now.isoformat(),
                    }
                ],
                "total": 1,
            }
            mock_response.raise_for_status = MagicMock()
            mock_get.return_value = mock_response

            reports, total = await client.get_drift_history("model-123")

            assert len(reports) == 1
            assert total == 1
            assert isinstance(reports[0], DriftReport)


class TestAsyncClientAlerts:
    """Tests for alert operations."""

    @pytest.mark.asyncio
    async def test_list_alerts(self) -> None:
        """Test listing alerts."""
        client = AsyncSentinelClient()

        with patch.object(client._client, "get", new_callable=AsyncMock) as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "items": [
                    {
                        "id": "alert-123",
                        "model_id": "model-123",
                        "severity": "warning",
                        "title": "Drift detected",
                        "message": "Feature age has drifted",
                        "created_at": datetime.utcnow().isoformat(),
                        "acknowledged": False,
                    }
                ],
                "total": 1,
            }
            mock_response.raise_for_status = MagicMock()
            mock_get.return_value = mock_response

            alerts, total = await client.list_alerts()

            assert len(alerts) == 1
            assert total == 1
            assert isinstance(alerts[0], Alert)

    @pytest.mark.asyncio
    async def test_list_alerts_with_filters(self) -> None:
        """Test listing alerts with filters."""
        client = AsyncSentinelClient()

        with patch.object(client._client, "get", new_callable=AsyncMock) as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"items": [], "total": 0}
            mock_response.raise_for_status = MagicMock()
            mock_get.return_value = mock_response

            await client.list_alerts(
                model_id="model-123",
                acknowledged=False,
                page=2,
                page_size=25,
            )

            call_args = mock_get.call_args
            params = call_args[1]["params"]
            assert params["model_id"] == "model-123"
            assert params["acknowledged"] is False
            assert params["page"] == 2
            assert params["page_size"] == 25

    @pytest.mark.asyncio
    async def test_acknowledge_alert(self) -> None:
        """Test acknowledging an alert."""
        client = AsyncSentinelClient()

        with patch.object(client._client, "post", new_callable=AsyncMock) as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "id": "alert-123",
                "model_id": "model-123",
                "severity": "warning",
                "title": "Drift detected",
                "message": "Feature age has drifted",
                "created_at": datetime.utcnow().isoformat(),
                "acknowledged": True,
                "acknowledged_by": "admin",
                "acknowledged_at": datetime.utcnow().isoformat(),
            }
            mock_response.raise_for_status = MagicMock()
            mock_post.return_value = mock_response

            result = await client.acknowledge_alert(
                alert_id="alert-123",
                acknowledged_by="admin",
            )

            mock_post.assert_called_once()
            assert isinstance(result, Alert)
            assert result.acknowledged is True

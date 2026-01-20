"""Integration tests for the REST API."""

import pytest
from fastapi.testclient import TestClient

from sentinel.api.app import create_app
from sentinel.core.config import SentinelConfig, set_config


@pytest.fixture
def client(tmp_path: str) -> TestClient:
    """Create test client with temporary storage."""
    import os

    db_path = os.path.join(str(tmp_path), "test.db")
    config = SentinelConfig()
    config.storage.sqlite_path = db_path
    set_config(config)

    app = create_app()
    return TestClient(app)


class TestHealthEndpoints:
    """Tests for health endpoints."""

    def test_health_check(self, client: TestClient) -> None:
        """Test health check endpoint."""
        response = client.get("/health")
        assert response.status_code == 200

        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data

    def test_readiness_check(self, client: TestClient) -> None:
        """Test readiness check endpoint."""
        response = client.get("/ready")
        assert response.status_code == 200

        data = response.json()
        assert "components" in data


class TestModelEndpoints:
    """Tests for model endpoints."""

    def test_create_model(self, client: TestClient) -> None:
        """Test creating a model."""
        response = client.post(
            "/models",
            json={
                "name": "test-model",
                "version": "1.0.0",
                "description": "Test model",
                "prediction_type": "classification",
            },
        )

        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "test-model"
        assert "id" in data

    def test_create_duplicate_model_fails(self, client: TestClient) -> None:
        """Test that creating duplicate model fails."""
        client.post("/models", json={"name": "duplicate-model"})
        response = client.post("/models", json={"name": "duplicate-model"})

        assert response.status_code == 409

    def test_get_model(self, client: TestClient) -> None:
        """Test getting a model."""
        # Create model
        create_response = client.post("/models", json={"name": "get-test"})
        model_id = create_response.json()["id"]

        # Get model
        response = client.get(f"/models/{model_id}")
        assert response.status_code == 200
        assert response.json()["id"] == model_id

    def test_get_nonexistent_model(self, client: TestClient) -> None:
        """Test getting a model that doesn't exist."""
        response = client.get("/models/nonexistent-id")
        assert response.status_code == 404

    def test_list_models(self, client: TestClient) -> None:
        """Test listing models."""
        # Create some models
        for i in range(3):
            client.post("/models", json={"name": f"list-test-{i}"})

        response = client.get("/models")
        assert response.status_code == 200

        data = response.json()
        assert "items" in data
        assert "total" in data
        assert data["total"] >= 3

    def test_delete_model(self, client: TestClient) -> None:
        """Test deleting a model."""
        create_response = client.post("/models", json={"name": "delete-test"})
        model_id = create_response.json()["id"]

        response = client.delete(f"/models/{model_id}")
        assert response.status_code == 204

        # Verify deleted
        get_response = client.get(f"/models/{model_id}")
        assert get_response.status_code == 404


class TestPredictionEndpoints:
    """Tests for prediction endpoints."""

    def test_log_prediction(self, client: TestClient) -> None:
        """Test logging a prediction."""
        # Create model first
        model_response = client.post("/models", json={"name": "pred-test"})
        model_id = model_response.json()["id"]

        # Log prediction
        response = client.post(
            "/predictions",
            json={
                "model_id": model_id,
                "features": {"age": 30, "income": 50000},
                "prediction": 1,
                "prediction_proba": [0.3, 0.7],
            },
        )

        assert response.status_code == 201
        assert "id" in response.json()

    def test_log_batch_predictions(self, client: TestClient) -> None:
        """Test logging batch predictions."""
        model_response = client.post("/models", json={"name": "batch-test"})
        model_id = model_response.json()["id"]

        predictions = [
            {
                "model_id": model_id,
                "features": {"age": 25 + i, "income": 40000 + i * 1000},
                "prediction": i % 2,
            }
            for i in range(10)
        ]

        response = client.post("/predictions/batch", json={"predictions": predictions})

        assert response.status_code == 200
        assert response.json()["count"] == 10

    def test_get_predictions(self, client: TestClient) -> None:
        """Test getting predictions."""
        model_response = client.post("/models", json={"name": "get-pred-test"})
        model_id = model_response.json()["id"]

        # Log some predictions
        for i in range(5):
            client.post(
                "/predictions",
                json={
                    "model_id": model_id,
                    "features": {"x": i},
                    "prediction": i,
                },
            )

        response = client.get("/predictions", params={"model_id": model_id})
        assert response.status_code == 200
        assert response.json()["total"] == 5


class TestDriftEndpoints:
    """Tests for drift endpoints."""

    def test_get_drift_status(self, client: TestClient) -> None:
        """Test getting drift status."""
        model_response = client.post("/models", json={"name": "drift-status-test"})
        model_id = model_response.json()["id"]

        response = client.get(f"/drift/{model_id}/status")
        assert response.status_code == 200
        assert response.json()["status"] == "unknown"

    def test_get_drift_status_nonexistent_model(self, client: TestClient) -> None:
        """Test getting drift status for nonexistent model."""
        response = client.get("/drift/nonexistent/status")
        assert response.status_code == 404


class TestModelEndpointsAdvanced:
    """Advanced tests for model endpoints."""

    def test_update_model(self, client: TestClient) -> None:
        """Test updating a model."""
        create_response = client.post(
            "/models",
            json={"name": "update-test", "description": "Original"},
        )
        model_id = create_response.json()["id"]

        response = client.patch(
            f"/models/{model_id}",
            json={"description": "Updated description", "warning_threshold": 0.15},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["description"] == "Updated description"
        assert data["warning_threshold"] == 0.15

    def test_update_nonexistent_model(self, client: TestClient) -> None:
        """Test updating a model that doesn't exist."""
        response = client.patch(
            "/models/nonexistent-id",
            json={"description": "Updated"},
        )
        assert response.status_code == 404

    def test_set_reference_data(self, client: TestClient) -> None:
        """Test setting reference data for a model."""
        create_response = client.post("/models", json={"name": "ref-data-test"})
        model_id = create_response.json()["id"]

        response = client.post(
            f"/models/{model_id}/reference",
            json={
                "feature_statistics": {
                    "age": {"mean": 35, "std": 10, "min": 18, "max": 80},
                    "income": {"mean": 50000, "std": 20000},
                },
                "n_samples": 1000,
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["model_id"] == model_id
        assert data["n_samples"] == 1000

    def test_get_reference_data(self, client: TestClient) -> None:
        """Test getting reference data for a model."""
        create_response = client.post("/models", json={"name": "get-ref-test"})
        model_id = create_response.json()["id"]

        # Set reference data first
        client.post(
            f"/models/{model_id}/reference",
            json={"feature_statistics": {"x": {"mean": 0}}, "n_samples": 100},
        )

        response = client.get(f"/models/{model_id}/reference")
        assert response.status_code == 200
        assert response.json()["n_samples"] == 100

    def test_get_reference_data_not_found(self, client: TestClient) -> None:
        """Test getting reference data when none exists."""
        create_response = client.post("/models", json={"name": "no-ref-test"})
        model_id = create_response.json()["id"]

        response = client.get(f"/models/{model_id}/reference")
        assert response.status_code == 404

    def test_list_models_pagination(self, client: TestClient) -> None:
        """Test model listing with pagination."""
        # Create several models
        for i in range(5):
            client.post("/models", json={"name": f"page-test-{i}"})

        # Get first page
        response = client.get("/models", params={"page": 1, "page_size": 2})
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 2
        assert data["has_more"] is True

        # Get later page
        response = client.get("/models", params={"page": 3, "page_size": 2})
        data = response.json()
        assert len(data["items"]) <= 2


class TestPredictionEndpointsAdvanced:
    """Advanced tests for prediction endpoints."""

    def test_log_prediction_nonexistent_model(self, client: TestClient) -> None:
        """Test logging prediction for nonexistent model."""
        response = client.post(
            "/predictions",
            json={
                "model_id": "nonexistent-id",
                "features": {"x": 1},
                "prediction": 1,
            },
        )
        assert response.status_code == 404

    def test_log_batch_empty(self, client: TestClient) -> None:
        """Test logging empty batch."""
        response = client.post("/predictions/batch", json={"predictions": []})
        assert response.status_code == 400

    def test_log_batch_nonexistent_model(self, client: TestClient) -> None:
        """Test logging batch with nonexistent model."""
        response = client.post(
            "/predictions/batch",
            json={
                "predictions": [
                    {"model_id": "nonexistent", "features": {"x": 1}, "prediction": 1}
                ]
            },
        )
        assert response.status_code == 404

    def test_get_prediction_count(self, client: TestClient) -> None:
        """Test getting prediction count."""
        model_response = client.post("/models", json={"name": "count-test"})
        model_id = model_response.json()["id"]

        # Log some predictions
        for i in range(7):
            client.post(
                "/predictions",
                json={"model_id": model_id, "features": {"x": i}, "prediction": i},
            )

        response = client.get("/predictions/count", params={"model_id": model_id})
        assert response.status_code == 200
        assert response.json()["count"] == 7

    def test_get_predictions_pagination(self, client: TestClient) -> None:
        """Test getting predictions with pagination."""
        model_response = client.post("/models", json={"name": "pred-page-test"})
        model_id = model_response.json()["id"]

        # Log several predictions
        for i in range(10):
            client.post(
                "/predictions",
                json={"model_id": model_id, "features": {"x": i}, "prediction": i},
            )

        # Get first page
        response = client.get(
            "/predictions", params={"model_id": model_id, "page": 1, "page_size": 3}
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 3
        assert data["total"] == 10
        assert data["has_more"] is True


class TestDriftEndpointsAdvanced:
    """Advanced tests for drift endpoints."""

    def test_trigger_drift_check_no_reference(self, client: TestClient) -> None:
        """Test triggering drift check without reference data."""
        model_response = client.post("/models", json={"name": "no-ref-drift"})
        model_id = model_response.json()["id"]

        response = client.post(f"/drift/{model_id}/check", json={})
        assert response.status_code == 400
        assert "reference" in response.json()["detail"].lower()

    def test_trigger_drift_check_no_predictions(self, client: TestClient) -> None:
        """Test triggering drift check without predictions."""
        model_response = client.post("/models", json={"name": "no-pred-drift"})
        model_id = model_response.json()["id"]

        # Set reference data
        client.post(
            f"/models/{model_id}/reference",
            json={"feature_statistics": {"x": {"mean": 0}}, "n_samples": 100},
        )

        response = client.post(f"/drift/{model_id}/check", json={})
        assert response.status_code == 400
        assert "prediction" in response.json()["detail"].lower()

    def test_get_drift_history_empty(self, client: TestClient) -> None:
        """Test getting drift history when empty."""
        model_response = client.post("/models", json={"name": "empty-history"})
        model_id = model_response.json()["id"]

        response = client.get(f"/drift/{model_id}/history")
        assert response.status_code == 200
        assert response.json()["total"] == 0
        assert response.json()["items"] == []

    def test_get_feature_drift_no_reports(self, client: TestClient) -> None:
        """Test getting feature drift when no reports exist."""
        model_response = client.post("/models", json={"name": "no-feature-drift"})
        model_id = model_response.json()["id"]

        response = client.get(f"/drift/{model_id}/features")
        assert response.status_code == 200
        assert response.json() == []

    def test_get_drift_report_not_found(self, client: TestClient) -> None:
        """Test getting nonexistent drift report."""
        model_response = client.post("/models", json={"name": "drift-report-test"})
        model_id = model_response.json()["id"]

        response = client.get(f"/drift/{model_id}/report/nonexistent-report")
        assert response.status_code == 404


class TestAlertEndpoints:
    """Tests for alert endpoints."""

    def test_list_alerts_empty(self, client: TestClient) -> None:
        """Test listing alerts when empty."""
        response = client.get("/alerts")
        assert response.status_code == 200
        assert response.json()["total"] == 0

    def test_get_alert_summary(self, client: TestClient) -> None:
        """Test getting alert summary."""
        response = client.get("/alerts/summary")
        assert response.status_code == 200
        assert "total" in response.json()
        assert "by_severity" in response.json()

    def test_get_alert_not_found(self, client: TestClient) -> None:
        """Test getting nonexistent alert."""
        response = client.get("/alerts/nonexistent-alert-id")
        assert response.status_code == 404

    def test_acknowledge_all_alerts_empty(self, client: TestClient) -> None:
        """Test acknowledging all alerts when none exist."""
        response = client.post("/alerts/acknowledge-all")
        assert response.status_code == 200
        assert response.json()["acknowledged"] == 0

    def test_list_alerts_pagination(self, client: TestClient) -> None:
        """Test listing alerts with pagination."""
        response = client.get("/alerts", params={"page": 1, "page_size": 10})
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert "total" in data
        assert "page" in data
        assert data["page"] == 1

    def test_get_alert_summary_with_model_filter(self, client: TestClient) -> None:
        """Test getting alert summary with model filter."""
        model_response = client.post("/models", json={"name": "alert-summary-model"})
        model_id = model_response.json()["id"]

        response = client.get("/alerts/summary", params={"model_id": model_id})
        assert response.status_code == 200
        assert response.json()["total"] == 0


class TestAPIValidation:
    """Tests for API input validation."""

    def test_create_model_missing_name(self, client: TestClient) -> None:
        """Test creating model without required name."""
        response = client.post("/models", json={})
        assert response.status_code == 422

    def test_create_model_with_features(self, client: TestClient) -> None:
        """Test creating model with feature definitions."""
        response = client.post(
            "/models",
            json={
                "name": "feature-model",
                "features": [
                    {"name": "age", "data_type": "numeric"},
                    {"name": "category", "data_type": "categorical"},
                ],
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert len(data["features"]) == 2

    def test_prediction_missing_required_fields(self, client: TestClient) -> None:
        """Test logging prediction without required fields."""
        response = client.post("/predictions", json={"model_id": "x"})
        assert response.status_code == 422

    def test_get_predictions_missing_model_id(self, client: TestClient) -> None:
        """Test getting predictions without model_id."""
        response = client.get("/predictions")
        assert response.status_code == 422

    def test_invalid_page_params(self, client: TestClient) -> None:
        """Test with invalid pagination parameters."""
        model_response = client.post("/models", json={"name": "invalid-page-test"})
        model_id = model_response.json()["id"]

        response = client.get("/predictions", params={"model_id": model_id, "page": 0})
        assert response.status_code == 422

        response = client.get(
            "/predictions", params={"model_id": model_id, "page_size": 0}
        )
        assert response.status_code == 422


class TestCORSAndHeaders:
    """Tests for CORS and response headers."""

    def test_cors_preflight(self, client: TestClient) -> None:
        """Test CORS preflight request."""
        response = client.options(
            "/health",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
            },
        )
        # CORS middleware should handle this
        assert response.status_code in (200, 204, 405)

    def test_content_type_json(self, client: TestClient) -> None:
        """Test that responses have correct content type."""
        response = client.get("/health")
        assert response.status_code == 200
        assert "application/json" in response.headers.get("content-type", "")

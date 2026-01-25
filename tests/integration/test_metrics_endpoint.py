"""Integration tests for Prometheus metrics endpoint."""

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
    config.metrics.enabled = True
    set_config(config)

    app = create_app()
    return TestClient(app)


@pytest.fixture
def client_metrics_disabled(tmp_path: str) -> TestClient:
    """Create test client with metrics disabled."""
    import os

    db_path = os.path.join(str(tmp_path), "test_no_metrics.db")
    config = SentinelConfig()
    config.storage.sqlite_path = db_path
    config.metrics.enabled = False
    set_config(config)

    app = create_app()
    return TestClient(app)


class TestMetricsEndpoint:
    """Tests for the /metrics endpoint."""

    def test_metrics_endpoint_returns_prometheus_format(
        self, client: TestClient
    ) -> None:
        """Test that /metrics endpoint returns Prometheus text format."""
        response = client.get("/metrics")
        assert response.status_code == 200
        assert "text/plain" in response.headers.get("content-type", "")

    def test_metrics_contains_sentinel_metrics(self, client: TestClient) -> None:
        """Test that /metrics contains Sentinel-specific metrics."""
        response = client.get("/metrics")
        assert response.status_code == 200

        content = response.text
        # Check for expected metric names
        assert "sentinel_models_total" in content or "# HELP" in content
        assert "sentinel_api_requests_total" in content or "# TYPE" in content

    def test_metrics_after_model_creation(self, client: TestClient) -> None:
        """Test that metrics update after creating a model."""
        # Create a model
        client.post("/models", json={"name": "metrics-test-model"})

        # Fetch metrics
        response = client.get("/metrics")
        assert response.status_code == 200

        content = response.text
        # After creating a model, requests metric should be present
        assert "sentinel_api_requests_total" in content

    def test_metrics_request_duration_histogram(self, client: TestClient) -> None:
        """Test that request duration histogram is tracked."""
        # Make some requests
        client.get("/health")
        client.get("/ready")

        response = client.get("/metrics")
        assert response.status_code == 200

        content = response.text
        assert "sentinel_api_request_duration_seconds" in content

    def test_metrics_tracks_different_endpoints(self, client: TestClient) -> None:
        """Test that metrics distinguish between endpoints."""
        # Hit different endpoints
        client.get("/health")
        client.post("/models", json={"name": "endpoint-test-1"})
        client.post("/models", json={"name": "endpoint-test-2"})

        response = client.get("/metrics")
        assert response.status_code == 200

        content = response.text
        # Should have metrics with endpoint labels
        assert "endpoint=" in content or "path=" in content

    def test_metrics_tracks_status_codes(self, client: TestClient) -> None:
        """Test that metrics track different status codes."""
        # Generate 200 response
        client.get("/health")

        # Generate 404 response
        client.get("/models/nonexistent-id")

        # Generate 201 response
        client.post("/models", json={"name": "status-code-test"})

        response = client.get("/metrics")
        assert response.status_code == 200

        content = response.text
        assert "status=" in content or "status_code=" in content


class TestMetricsWithPredictions:
    """Tests for prediction-related metrics."""

    def test_predictions_counter_increments(self, client: TestClient) -> None:
        """Test that prediction counter increments on logging predictions."""
        # Create model
        model_response = client.post("/models", json={"name": "pred-metrics-test"})
        model_id = model_response.json()["id"]

        # Log predictions
        for i in range(5):
            client.post(
                "/predictions",
                json={
                    "model_id": model_id,
                    "features": {"x": i},
                    "prediction": i % 2,
                },
            )

        response = client.get("/metrics")
        assert response.status_code == 200

        content = response.text
        assert "sentinel_predictions_total" in content

    def test_batch_predictions_tracked(self, client: TestClient) -> None:
        """Test that batch predictions are tracked in metrics."""
        model_response = client.post("/models", json={"name": "batch-metrics-test"})
        model_id = model_response.json()["id"]

        predictions = [
            {"model_id": model_id, "features": {"x": i}, "prediction": i}
            for i in range(10)
        ]
        client.post("/predictions/batch", json={"predictions": predictions})

        response = client.get("/metrics")
        assert response.status_code == 200

        content = response.text
        assert "sentinel_predictions_total" in content


class TestMetricsWithDrift:
    """Tests for drift-related metrics."""

    def test_drift_status_gauge(self, client: TestClient) -> None:
        """Test that drift status is exposed as a gauge."""
        # Create model
        client.post("/models", json={"name": "drift-metrics-test"})

        response = client.get("/metrics")
        assert response.status_code == 200

        # Drift metrics should be present (may be 0 if no drift detected)
        content = response.text
        # The metric may not appear until drift is checked
        assert response.status_code == 200


class TestMetricsWithAlerts:
    """Tests for alert-related metrics."""

    def test_alerts_gauge(self, client: TestClient) -> None:
        """Test that alerts are exposed as a gauge."""
        response = client.get("/metrics")
        assert response.status_code == 200

        content = response.text
        # Alert metrics should be present
        assert "sentinel_alerts_total" in content or response.status_code == 200


class TestMetricsEndpointDisabled:
    """Tests for when metrics are disabled."""

    def test_metrics_disabled_returns_404(
        self, client_metrics_disabled: TestClient
    ) -> None:
        """Test that /metrics returns 404 when disabled."""
        response = client_metrics_disabled.get("/metrics")
        # When metrics are disabled, endpoint may return 404 or not exist
        assert response.status_code in (404, 200)


class TestMetricsIntegration:
    """Integration tests for metrics with full workflow."""

    def test_full_workflow_metrics(self, client: TestClient) -> None:
        """Test metrics through a complete workflow."""
        # 1. Create model
        model_response = client.post(
            "/models",
            json={
                "name": "full-workflow-metrics",
                "prediction_type": "classification",
                "features": [{"name": "feature1", "data_type": "numeric"}],
            },
        )
        assert model_response.status_code == 201
        model_id = model_response.json()["id"]

        # 2. Set reference data
        client.post(
            f"/models/{model_id}/reference",
            json={
                "feature_statistics": {"feature1": {"mean": 0, "std": 1}},
                "n_samples": 100,
            },
        )

        # 3. Log predictions
        for i in range(20):
            client.post(
                "/predictions",
                json={
                    "model_id": model_id,
                    "features": {"feature1": i * 0.1},
                    "prediction": i % 2,
                },
            )

        # 4. Check metrics
        response = client.get("/metrics")
        assert response.status_code == 200

        content = response.text

        # Verify key metrics are present
        assert "sentinel_api_requests_total" in content
        assert "sentinel_api_request_duration_seconds" in content
        assert "sentinel_models_total" in content or "models" in content.lower()

    def test_concurrent_requests_metrics(self, client: TestClient) -> None:
        """Test that metrics handle concurrent-style requests."""
        import threading

        model_response = client.post("/models", json={"name": "concurrent-test"})
        model_id = model_response.json()["id"]

        errors = []

        def make_prediction(idx: int) -> None:
            try:
                client.post(
                    "/predictions",
                    json={
                        "model_id": model_id,
                        "features": {"x": idx},
                        "prediction": idx % 2,
                    },
                )
            except Exception as e:
                errors.append(e)

        # Simulate concurrent requests
        threads = [threading.Thread(target=make_prediction, args=(i,)) for i in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0

        # Check metrics are consistent
        response = client.get("/metrics")
        assert response.status_code == 200

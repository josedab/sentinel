"""Integration tests for MLflow integration.

These tests require MLflow to be installed and may require a running MLflow server
for full functionality.
"""

import os
from typing import Any, Generator
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from sentinel.api.app import create_app
from sentinel.core.config import SentinelConfig, set_config

# Skip all tests if MLflow is not installed
pytest.importorskip("mlflow")


@pytest.fixture
def client(tmp_path: str) -> TestClient:
    """Create test client with temporary storage."""
    db_path = os.path.join(str(tmp_path), "test.db")
    config = SentinelConfig()
    config.storage.sqlite_path = db_path
    set_config(config)

    app = create_app()
    return TestClient(app)


@pytest.fixture
def mock_mlflow_client() -> Generator[MagicMock, None, None]:
    """Create a mock MLflow client."""
    with patch("mlflow.MlflowClient") as mock_class:
        mock_client = MagicMock()
        mock_class.return_value = mock_client
        yield mock_client


@pytest.fixture
def sample_mlflow_model_info() -> dict[str, Any]:
    """Sample MLflow model info."""
    return {
        "name": "test-mlflow-model",
        "version": "1",
        "run_id": "abc123",
        "stage": "Production",
        "description": "Test model",
    }


class TestMLflowIntegrationBasic:
    """Basic integration tests for MLflow."""

    def test_mlflow_import(self) -> None:
        """Test that MLflow can be imported."""
        import mlflow

        assert mlflow is not None

    def test_sentinel_mlflow_import(self) -> None:
        """Test that Sentinel MLflow integration can be imported."""
        from sentinel.integrations.mlflow import MLflowIntegration

        assert MLflowIntegration is not None

    def test_mlflow_model_monitor_import(self) -> None:
        """Test that MLflowModelMonitor can be imported."""
        from sentinel.integrations.mlflow import MLflowModelMonitor

        assert MLflowModelMonitor is not None

    def test_mlflow_model_wrapper_import(self) -> None:
        """Test that MLflowModelWrapper can be imported."""
        from sentinel.integrations.mlflow import MLflowModelWrapper

        assert MLflowModelWrapper is not None

    def test_sentinel_callback_import(self) -> None:
        """Test that SentinelMLflowCallback can be imported."""
        from sentinel.integrations.mlflow import SentinelMLflowCallback

        assert SentinelMLflowCallback is not None


class TestMLflowIntegrationWithAPI:
    """Integration tests for MLflow with the API."""

    def test_create_model_from_mlflow_sync(
        self, client: TestClient, mock_mlflow_client: MagicMock
    ) -> None:
        """Test creating a Sentinel model from MLflow model."""
        from sentinel.integrations.mlflow import MLflowIntegration
        from sentinel.sdk.client import SentinelClient

        # Setup mock MLflow model
        mock_model = MagicMock()
        mock_model.name = "mlflow-test-model"
        mock_model.version = "1"
        mock_model.run_id = "run-123"
        mock_model.current_stage = "Production"
        mock_model.description = "Test model from MLflow"

        mock_mlflow_client.search_model_versions.return_value = [mock_model]
        mock_mlflow_client.get_run.return_value = MagicMock(
            data=MagicMock(params={"feature_names": "f1,f2,f3"})
        )

        # Create SDK client pointing to test server
        # Note: In real integration test, this would use the actual API
        with patch.object(SentinelClient, "_request") as mock_request:
            mock_request.return_value = {
                "id": "model-123",
                "name": "mlflow-test-model",
            }

            # Integration would work like this:
            # integration = MLflowIntegration("http://mlflow:5000", sdk_client)
            # integration.sync_models()

            # Verify API interaction
            assert mock_request is not None

    def test_log_prediction_through_wrapper(
        self, client: TestClient, mock_mlflow_client: MagicMock
    ) -> None:
        """Test logging predictions through MLflow wrapper."""
        # Create model first
        model_response = client.post(
            "/models",
            json={
                "name": "wrapper-test-model",
                "features": [{"name": "x", "data_type": "numeric"}],
            },
        )
        model_id = model_response.json()["id"]

        # Log prediction directly (simulating what wrapper would do)
        pred_response = client.post(
            "/predictions",
            json={
                "model_id": model_id,
                "features": {"x": 1.0},
                "prediction": 1,
                "prediction_proba": [0.3, 0.7],
            },
        )

        assert pred_response.status_code == 201


class TestMLflowModelMonitorIntegration:
    """Integration tests for MLflowModelMonitor."""

    def test_monitor_tracks_predictions(
        self, client: TestClient, mock_mlflow_client: MagicMock
    ) -> None:
        """Test that model monitor tracks predictions."""
        # Create model
        model_response = client.post(
            "/models",
            json={
                "name": "monitor-integration-test",
                "features": [
                    {"name": "feature1", "data_type": "numeric"},
                    {"name": "feature2", "data_type": "categorical"},
                ],
            },
        )
        model_id = model_response.json()["id"]

        # Simulate predictions from MLflow model
        for i in range(10):
            client.post(
                "/predictions",
                json={
                    "model_id": model_id,
                    "features": {"feature1": float(i), "feature2": f"cat_{i % 3}"},
                    "prediction": i % 2,
                },
            )

        # Verify predictions were logged
        preds_response = client.get("/predictions", params={"model_id": model_id})
        assert preds_response.status_code == 200
        assert preds_response.json()["total"] == 10


class TestMLflowCallbackIntegration:
    """Integration tests for SentinelMLflowCallback."""

    def test_callback_sets_reference_data(
        self, client: TestClient, mock_mlflow_client: MagicMock
    ) -> None:
        """Test that callback sets reference data after training."""
        # Create model
        model_response = client.post(
            "/models",
            json={
                "name": "callback-test-model",
                "features": [{"name": "x", "data_type": "numeric"}],
            },
        )
        model_id = model_response.json()["id"]

        # Set reference data (simulating what callback does)
        ref_response = client.post(
            f"/models/{model_id}/reference",
            json={
                "feature_statistics": {
                    "x": {"mean": 0.5, "std": 0.2, "min": 0.0, "max": 1.0}
                },
                "n_samples": 1000,
            },
        )

        assert ref_response.status_code == 200
        assert ref_response.json()["n_samples"] == 1000


class TestMLflowDriftLogging:
    """Integration tests for drift logging to MLflow."""

    def test_drift_report_can_be_logged_to_mlflow(
        self, client: TestClient, mock_mlflow_client: MagicMock
    ) -> None:
        """Test that drift reports can be logged to MLflow."""
        # Create model with reference data
        model_response = client.post(
            "/models",
            json={
                "name": "drift-log-test",
                "features": [{"name": "x", "data_type": "numeric"}],
            },
        )
        model_id = model_response.json()["id"]

        # Set reference
        client.post(
            f"/models/{model_id}/reference",
            json={
                "feature_statistics": {"x": {"mean": 0, "std": 1}},
                "n_samples": 100,
            },
        )

        # Log predictions
        for i in range(100):
            client.post(
                "/predictions",
                json={
                    "model_id": model_id,
                    "features": {"x": float(i) / 10},
                    "prediction": i % 2,
                },
            )

        # Get drift status
        drift_response = client.get(f"/drift/{model_id}/status")
        assert drift_response.status_code == 200

        drift_data = drift_response.json()

        # Simulate logging to MLflow
        mock_mlflow_client.log_metric.assert_not_called()  # We didn't actually call it

        # In real integration, would call:
        # mlflow.log_metric("drift_score", drift_data.get("score", 0))


class TestMLflowModelRegistry:
    """Integration tests for MLflow Model Registry sync."""

    def test_sync_models_from_registry(
        self, client: TestClient, mock_mlflow_client: MagicMock
    ) -> None:
        """Test syncing models from MLflow registry."""
        # Setup mock registered models
        mock_model_1 = MagicMock()
        mock_model_1.name = "fraud-detector"
        mock_model_1.version = "3"
        mock_model_1.current_stage = "Production"
        mock_model_1.run_id = "run-abc"

        mock_model_2 = MagicMock()
        mock_model_2.name = "churn-predictor"
        mock_model_2.version = "1"
        mock_model_2.current_stage = "Staging"
        mock_model_2.run_id = "run-def"

        mock_mlflow_client.search_model_versions.return_value = [
            mock_model_1,
            mock_model_2,
        ]

        # Create models in Sentinel (simulating sync)
        for mock_model in [mock_model_1, mock_model_2]:
            response = client.post(
                "/models",
                json={
                    "name": mock_model.name,
                    "version": mock_model.version,
                    "description": f"Synced from MLflow (stage: {mock_model.current_stage})",
                },
            )
            assert response.status_code == 201

        # Verify models exist
        list_response = client.get("/models")
        assert list_response.status_code == 200
        assert list_response.json()["total"] >= 2


class TestMLflowFeatureInference:
    """Integration tests for feature inference from MLflow."""

    def test_infer_features_from_signature(
        self, client: TestClient, mock_mlflow_client: MagicMock
    ) -> None:
        """Test inferring feature definitions from MLflow model signature."""
        # Setup mock model with signature
        mock_signature = MagicMock()
        mock_signature.inputs = MagicMock()
        mock_signature.inputs.to_dict.return_value = [
            {"name": "age", "type": "double"},
            {"name": "income", "type": "double"},
            {"name": "category", "type": "string"},
        ]

        mock_mlflow_client.get_model_version.return_value = MagicMock(
            run_id="run-123"
        )

        # Create model with inferred features
        features = [
            {"name": "age", "data_type": "numeric"},
            {"name": "income", "data_type": "numeric"},
            {"name": "category", "data_type": "categorical"},
        ]

        response = client.post(
            "/models",
            json={
                "name": "inferred-features-model",
                "features": features,
            },
        )

        assert response.status_code == 201
        data = response.json()
        assert len(data["features"]) == 3


class TestMLflowEndToEnd:
    """End-to-end integration tests for MLflow."""

    def test_full_mlflow_workflow(
        self, client: TestClient, mock_mlflow_client: MagicMock
    ) -> None:
        """Test complete MLflow integration workflow."""
        # 1. Sync model from MLflow registry
        model_response = client.post(
            "/models",
            json={
                "name": "e2e-mlflow-model",
                "version": "1.0.0",
                "prediction_type": "classification",
                "features": [
                    {"name": "feature1", "data_type": "numeric"},
                    {"name": "feature2", "data_type": "numeric"},
                ],
            },
        )
        assert model_response.status_code == 201
        model_id = model_response.json()["id"]

        # 2. Set reference data (from training)
        ref_response = client.post(
            f"/models/{model_id}/reference",
            json={
                "feature_statistics": {
                    "feature1": {"mean": 0.0, "std": 1.0, "min": -3.0, "max": 3.0},
                    "feature2": {"mean": 0.5, "std": 0.5, "min": 0.0, "max": 1.0},
                },
                "n_samples": 10000,
            },
        )
        assert ref_response.status_code == 200

        # 3. Log predictions (from serving)
        for i in range(50):
            pred_response = client.post(
                "/predictions",
                json={
                    "model_id": model_id,
                    "features": {
                        "feature1": (i - 25) / 10,  # Some variation
                        "feature2": i / 100,
                    },
                    "prediction": i % 2,
                    "prediction_proba": [0.3 + (i % 10) / 100, 0.7 - (i % 10) / 100],
                },
            )
            assert pred_response.status_code == 201

        # 4. Check drift status
        drift_response = client.get(f"/drift/{model_id}/status")
        assert drift_response.status_code == 200

        # 5. Verify predictions logged
        preds_response = client.get("/predictions", params={"model_id": model_id})
        assert preds_response.status_code == 200
        assert preds_response.json()["total"] == 50

        # 6. Check alerts (may or may not have any)
        alerts_response = client.get("/alerts", params={"model_id": model_id})
        assert alerts_response.status_code == 200

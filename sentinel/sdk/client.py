"""Synchronous Python client for Sentinel API."""

from datetime import datetime
from typing import Any

import httpx

from sentinel.core.models import (
    Alert,
    DriftReport,
    Feature,
    ModelConfig,
    Prediction,
    ReferenceDataset,
)
from sentinel.core.types import DriftStatus
from sentinel.exceptions import APIError, ConnectionError as SentinelConnectionError


class SentinelClient:
    """Synchronous client for interacting with the Sentinel API.

    Example:
        ```python
        client = SentinelClient("http://localhost:8000")

        # Register a model
        model = client.register_model("my-model", features=[...])

        # Log predictions
        client.log_prediction(
            model_id=model.id,
            features={"feature1": 1.0, "feature2": "a"},
            prediction=1,
        )

        # Check drift status
        status = client.get_drift_status(model.id)
        ```
    """

    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        api_key: str | None = None,
        timeout: float = 30.0,
    ) -> None:
        """Initialize the client.

        Args:
            base_url: Base URL of the Sentinel API.
            api_key: Optional API key for authentication.
            timeout: Request timeout in seconds.
        """
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout

        headers = {}
        if api_key:
            headers["X-API-Key"] = api_key

        self._client = httpx.Client(
            base_url=self.base_url,
            headers=headers,
            timeout=timeout,
        )

    def __enter__(self) -> "SentinelClient":
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def close(self) -> None:
        """Close the HTTP client."""
        self._client.close()

    def _handle_response(self, response: httpx.Response) -> dict[str, Any]:
        """Handle API response and raise errors if needed."""
        try:
            response.raise_for_status()
            if response.status_code == 204:
                return {}
            return response.json()
        except httpx.HTTPStatusError as e:
            try:
                detail = e.response.json().get("detail", str(e))
            except Exception:
                detail = str(e)
            raise APIError(detail, e.response.status_code) from e
        except httpx.RequestError as e:
            raise SentinelConnectionError(self.base_url, str(e)) from e

    # --- Health ---

    def health_check(self) -> dict[str, Any]:
        """Check API health.

        Returns:
            Health status information.
        """
        response = self._client.get("/health")
        return self._handle_response(response)

    def readiness_check(self) -> dict[str, Any]:
        """Check API readiness.

        Returns:
            Readiness status with component info.
        """
        response = self._client.get("/ready")
        return self._handle_response(response)

    # --- Models ---

    def register_model(
        self,
        name: str,
        version: str = "1.0.0",
        description: str | None = None,
        features: list[Feature] | None = None,
        prediction_type: str = "classification",
        **kwargs: Any,
    ) -> ModelConfig:
        """Register a new model.

        Args:
            name: Model name.
            version: Model version.
            description: Optional description.
            features: Feature definitions.
            prediction_type: 'classification' or 'regression'.
            **kwargs: Additional model configuration.

        Returns:
            Created model configuration.
        """
        data = {
            "name": name,
            "version": version,
            "description": description,
            "features": [f.model_dump() for f in (features or [])],
            "prediction_type": prediction_type,
            **kwargs,
        }
        response = self._client.post("/models", json=data)
        return ModelConfig(**self._handle_response(response))

    def get_model(self, model_id: str) -> ModelConfig:
        """Get a model by ID.

        Args:
            model_id: Model identifier.

        Returns:
            Model configuration.
        """
        response = self._client.get(f"/models/{model_id}")
        return ModelConfig(**self._handle_response(response))

    def get_model_by_name(self, name: str) -> ModelConfig | None:
        """Get a model by name.

        Args:
            name: Model name.

        Returns:
            Model configuration or None.
        """
        response = self._client.get("/models", params={"page_size": 100})
        data = self._handle_response(response)
        for item in data.get("items", []):
            if item.get("name") == name:
                return ModelConfig(**item)
        return None

    def list_models(
        self,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[ModelConfig], int]:
        """List all models.

        Args:
            page: Page number.
            page_size: Items per page.

        Returns:
            Tuple of (models list, total count).
        """
        response = self._client.get(
            "/models",
            params={"page": page, "page_size": page_size},
        )
        data = self._handle_response(response)
        models = [ModelConfig(**item) for item in data.get("items", [])]
        return models, data.get("total", 0)

    def delete_model(self, model_id: str) -> None:
        """Delete a model.

        Args:
            model_id: Model identifier.
        """
        response = self._client.delete(f"/models/{model_id}")
        self._handle_response(response)

    # --- Reference Data ---

    def set_reference_data(
        self,
        model_id: str,
        feature_statistics: dict[str, dict[str, Any]],
        n_samples: int,
        prediction_statistics: dict[str, Any] | None = None,
    ) -> ReferenceDataset:
        """Set reference data for a model.

        Args:
            model_id: Model identifier.
            feature_statistics: Per-feature statistics.
            n_samples: Number of reference samples.
            prediction_statistics: Optional prediction statistics.

        Returns:
            Created reference dataset.
        """
        data = {
            "feature_statistics": feature_statistics,
            "n_samples": n_samples,
            "prediction_statistics": prediction_statistics,
        }
        response = self._client.post(f"/models/{model_id}/reference", json=data)
        return ReferenceDataset(**self._handle_response(response))

    def get_reference_data(self, model_id: str) -> ReferenceDataset:
        """Get reference data for a model.

        Args:
            model_id: Model identifier.

        Returns:
            Reference dataset.
        """
        response = self._client.get(f"/models/{model_id}/reference")
        return ReferenceDataset(**self._handle_response(response))

    # --- Predictions ---

    def log_prediction(
        self,
        model_id: str,
        features: dict[str, Any],
        prediction: Any,
        prediction_proba: list[float] | None = None,
        actual: Any | None = None,
        timestamp: datetime | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Log a single prediction.

        Args:
            model_id: Model identifier.
            features: Input feature values.
            prediction: Model prediction.
            prediction_proba: Prediction probabilities.
            actual: Ground truth value.
            timestamp: Prediction timestamp.
            metadata: Additional metadata.

        Returns:
            Prediction ID.
        """
        data = {
            "model_id": model_id,
            "features": features,
            "prediction": prediction,
            "prediction_proba": prediction_proba,
            "actual": actual,
            "timestamp": timestamp.isoformat() if timestamp else None,
            "metadata": metadata or {},
        }
        response = self._client.post("/predictions", json=data)
        return self._handle_response(response).get("id", "")

    def log_predictions_batch(
        self,
        predictions: list[dict[str, Any]],
    ) -> int:
        """Log multiple predictions.

        Args:
            predictions: List of prediction dicts.

        Returns:
            Number of predictions logged.
        """
        # Convert timestamps to ISO format
        for p in predictions:
            if "timestamp" in p and p["timestamp"]:
                if isinstance(p["timestamp"], datetime):
                    p["timestamp"] = p["timestamp"].isoformat()

        response = self._client.post(
            "/predictions/batch",
            json={"predictions": predictions},
        )
        return self._handle_response(response).get("count", 0)

    def get_predictions(
        self,
        model_id: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[Prediction], int]:
        """Get predictions for a model.

        Args:
            model_id: Model identifier.
            start_time: Start of time range.
            end_time: End of time range.
            page: Page number.
            page_size: Items per page.

        Returns:
            Tuple of (predictions list, total count).
        """
        params: dict[str, Any] = {
            "model_id": model_id,
            "page": page,
            "page_size": page_size,
        }
        if start_time:
            params["start_time"] = start_time.isoformat()
        if end_time:
            params["end_time"] = end_time.isoformat()

        response = self._client.get("/predictions", params=params)
        data = self._handle_response(response)
        predictions = [Prediction(**item) for item in data.get("items", [])]
        return predictions, data.get("total", 0)

    # --- Drift ---

    def get_drift_status(self, model_id: str) -> dict[str, Any]:
        """Get current drift status for a model.

        Args:
            model_id: Model identifier.

        Returns:
            Drift status information.
        """
        response = self._client.get(f"/drift/{model_id}/status")
        return self._handle_response(response)

    def trigger_drift_check(
        self,
        model_id: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> DriftReport:
        """Trigger an immediate drift check.

        Args:
            model_id: Model identifier.
            start_time: Start of period.
            end_time: End of period.

        Returns:
            Drift report.
        """
        data = {}
        if start_time:
            data["start_time"] = start_time.isoformat()
        if end_time:
            data["end_time"] = end_time.isoformat()

        response = self._client.post(f"/drift/{model_id}/check", json=data)
        return DriftReport(**self._handle_response(response))

    def get_drift_history(
        self,
        model_id: str,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[DriftReport], int]:
        """Get drift report history.

        Args:
            model_id: Model identifier.
            page: Page number.
            page_size: Items per page.

        Returns:
            Tuple of (reports list, total count).
        """
        response = self._client.get(
            f"/drift/{model_id}/history",
            params={"page": page, "page_size": page_size},
        )
        data = self._handle_response(response)
        reports = [DriftReport(**item) for item in data.get("items", [])]
        return reports, data.get("total", 0)

    # --- Alerts ---

    def list_alerts(
        self,
        model_id: str | None = None,
        acknowledged: bool | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[Alert], int]:
        """List alerts.

        Args:
            model_id: Filter by model.
            acknowledged: Filter by status.
            page: Page number.
            page_size: Items per page.

        Returns:
            Tuple of (alerts list, total count).
        """
        params: dict[str, Any] = {"page": page, "page_size": page_size}
        if model_id:
            params["model_id"] = model_id
        if acknowledged is not None:
            params["acknowledged"] = acknowledged

        response = self._client.get("/alerts", params=params)
        data = self._handle_response(response)
        alerts = [Alert(**item) for item in data.get("items", [])]
        return alerts, data.get("total", 0)

    def acknowledge_alert(
        self,
        alert_id: str,
        acknowledged_by: str | None = None,
    ) -> Alert:
        """Acknowledge an alert.

        Args:
            alert_id: Alert identifier.
            acknowledged_by: Who is acknowledging.

        Returns:
            Updated alert.
        """
        response = self._client.post(
            f"/alerts/{alert_id}/acknowledge",
            json={"acknowledged_by": acknowledged_by},
        )
        return Alert(**self._handle_response(response))

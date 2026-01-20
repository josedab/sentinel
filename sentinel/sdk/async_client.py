"""Asynchronous Python client for Sentinel API."""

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
from sentinel.exceptions import APIError, ConnectionError as SentinelConnectionError


class AsyncSentinelClient:
    """Asynchronous client for interacting with the Sentinel API.

    Example:
        ```python
        async with AsyncSentinelClient("http://localhost:8000") as client:
            # Register a model
            model = await client.register_model("my-model")

            # Log predictions
            await client.log_prediction(
                model_id=model.id,
                features={"feature1": 1.0},
                prediction=1,
            )
        ```
    """

    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        api_key: str | None = None,
        timeout: float = 30.0,
    ) -> None:
        """Initialize the async client.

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

        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers=headers,
            timeout=timeout,
        )

    async def __aenter__(self) -> "AsyncSentinelClient":
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.close()

    async def close(self) -> None:
        """Close the HTTP client."""
        await self._client.aclose()

    async def _handle_response(self, response: httpx.Response) -> dict[str, Any]:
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

    async def health_check(self) -> dict[str, Any]:
        """Check API health."""
        response = await self._client.get("/health")
        return await self._handle_response(response)

    async def readiness_check(self) -> dict[str, Any]:
        """Check API readiness."""
        response = await self._client.get("/ready")
        return await self._handle_response(response)

    # --- Models ---

    async def register_model(
        self,
        name: str,
        version: str = "1.0.0",
        description: str | None = None,
        features: list[Feature] | None = None,
        prediction_type: str = "classification",
        **kwargs: Any,
    ) -> ModelConfig:
        """Register a new model."""
        data = {
            "name": name,
            "version": version,
            "description": description,
            "features": [f.model_dump() for f in (features or [])],
            "prediction_type": prediction_type,
            **kwargs,
        }
        response = await self._client.post("/models", json=data)
        return ModelConfig(**await self._handle_response(response))

    async def get_model(self, model_id: str) -> ModelConfig:
        """Get a model by ID."""
        response = await self._client.get(f"/models/{model_id}")
        return ModelConfig(**await self._handle_response(response))

    async def list_models(
        self,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[ModelConfig], int]:
        """List all models."""
        response = await self._client.get(
            "/models",
            params={"page": page, "page_size": page_size},
        )
        data = await self._handle_response(response)
        models = [ModelConfig(**item) for item in data.get("items", [])]
        return models, data.get("total", 0)

    async def delete_model(self, model_id: str) -> None:
        """Delete a model."""
        response = await self._client.delete(f"/models/{model_id}")
        await self._handle_response(response)

    # --- Reference Data ---

    async def set_reference_data(
        self,
        model_id: str,
        feature_statistics: dict[str, dict[str, Any]],
        n_samples: int,
        prediction_statistics: dict[str, Any] | None = None,
    ) -> ReferenceDataset:
        """Set reference data for a model."""
        data = {
            "feature_statistics": feature_statistics,
            "n_samples": n_samples,
            "prediction_statistics": prediction_statistics,
        }
        response = await self._client.post(f"/models/{model_id}/reference", json=data)
        return ReferenceDataset(**await self._handle_response(response))

    async def get_reference_data(self, model_id: str) -> ReferenceDataset:
        """Get reference data for a model."""
        response = await self._client.get(f"/models/{model_id}/reference")
        return ReferenceDataset(**await self._handle_response(response))

    # --- Predictions ---

    async def log_prediction(
        self,
        model_id: str,
        features: dict[str, Any],
        prediction: Any,
        prediction_proba: list[float] | None = None,
        actual: Any | None = None,
        timestamp: datetime | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Log a single prediction."""
        data = {
            "model_id": model_id,
            "features": features,
            "prediction": prediction,
            "prediction_proba": prediction_proba,
            "actual": actual,
            "timestamp": timestamp.isoformat() if timestamp else None,
            "metadata": metadata or {},
        }
        response = await self._client.post("/predictions", json=data)
        return (await self._handle_response(response)).get("id", "")

    async def log_predictions_batch(
        self,
        predictions: list[dict[str, Any]],
    ) -> int:
        """Log multiple predictions."""
        for p in predictions:
            if "timestamp" in p and p["timestamp"]:
                if isinstance(p["timestamp"], datetime):
                    p["timestamp"] = p["timestamp"].isoformat()

        response = await self._client.post(
            "/predictions/batch",
            json={"predictions": predictions},
        )
        return (await self._handle_response(response)).get("count", 0)

    async def get_predictions(
        self,
        model_id: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[Prediction], int]:
        """Get predictions for a model."""
        params: dict[str, Any] = {
            "model_id": model_id,
            "page": page,
            "page_size": page_size,
        }
        if start_time:
            params["start_time"] = start_time.isoformat()
        if end_time:
            params["end_time"] = end_time.isoformat()

        response = await self._client.get("/predictions", params=params)
        data = await self._handle_response(response)
        predictions = [Prediction(**item) for item in data.get("items", [])]
        return predictions, data.get("total", 0)

    # --- Drift ---

    async def get_drift_status(self, model_id: str) -> dict[str, Any]:
        """Get current drift status for a model."""
        response = await self._client.get(f"/drift/{model_id}/status")
        return await self._handle_response(response)

    async def trigger_drift_check(
        self,
        model_id: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> DriftReport:
        """Trigger an immediate drift check."""
        data = {}
        if start_time:
            data["start_time"] = start_time.isoformat()
        if end_time:
            data["end_time"] = end_time.isoformat()

        response = await self._client.post(f"/drift/{model_id}/check", json=data)
        return DriftReport(**await self._handle_response(response))

    async def get_drift_history(
        self,
        model_id: str,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[DriftReport], int]:
        """Get drift report history."""
        response = await self._client.get(
            f"/drift/{model_id}/history",
            params={"page": page, "page_size": page_size},
        )
        data = await self._handle_response(response)
        reports = [DriftReport(**item) for item in data.get("items", [])]
        return reports, data.get("total", 0)

    # --- Alerts ---

    async def list_alerts(
        self,
        model_id: str | None = None,
        acknowledged: bool | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[Alert], int]:
        """List alerts."""
        params: dict[str, Any] = {"page": page, "page_size": page_size}
        if model_id:
            params["model_id"] = model_id
        if acknowledged is not None:
            params["acknowledged"] = acknowledged

        response = await self._client.get("/alerts", params=params)
        data = await self._handle_response(response)
        alerts = [Alert(**item) for item in data.get("items", [])]
        return alerts, data.get("total", 0)

    async def acknowledge_alert(
        self,
        alert_id: str,
        acknowledged_by: str | None = None,
    ) -> Alert:
        """Acknowledge an alert."""
        response = await self._client.post(
            f"/alerts/{alert_id}/acknowledge",
            json={"acknowledged_by": acknowledged_by},
        )
        return Alert(**await self._handle_response(response))

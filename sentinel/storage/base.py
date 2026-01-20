"""Abstract storage interface for Sentinel."""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

from sentinel.core.models import (
    Alert,
    DriftReport,
    ModelConfig,
    Prediction,
    ReferenceDataset,
)


class Storage(ABC):
    """Abstract base class for storage backends."""

    # --- Lifecycle Methods ---

    @abstractmethod
    async def initialize(self) -> None:
        """Initialize the storage backend (create tables, etc.)."""
        pass

    @abstractmethod
    async def close(self) -> None:
        """Close connections and cleanup resources."""
        pass

    async def __aenter__(self) -> "Storage":
        """Async context manager entry."""
        await self.initialize()
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Async context manager exit."""
        await self.close()

    # --- Model Operations ---

    @abstractmethod
    async def save_model(self, model: ModelConfig) -> ModelConfig:
        """Save a model configuration.

        Args:
            model: Model configuration to save.

        Returns:
            Saved model configuration.
        """
        pass

    @abstractmethod
    async def get_model(self, model_id: str) -> ModelConfig | None:
        """Get a model by ID.

        Args:
            model_id: Model identifier.

        Returns:
            Model configuration if found, None otherwise.
        """
        pass

    @abstractmethod
    async def get_model_by_name(self, name: str) -> ModelConfig | None:
        """Get a model by name.

        Args:
            name: Model name.

        Returns:
            Model configuration if found, None otherwise.
        """
        pass

    @abstractmethod
    async def list_models(
        self,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[ModelConfig], int]:
        """List all models with pagination.

        Args:
            limit: Maximum number of models to return.
            offset: Number of models to skip.

        Returns:
            Tuple of (models list, total count).
        """
        pass

    @abstractmethod
    async def delete_model(self, model_id: str) -> bool:
        """Delete a model and all associated data.

        Args:
            model_id: Model identifier.

        Returns:
            True if deleted, False if not found.
        """
        pass

    @abstractmethod
    async def update_model(self, model: ModelConfig) -> ModelConfig:
        """Update a model configuration.

        Args:
            model: Updated model configuration.

        Returns:
            Updated model.
        """
        pass

    # --- Prediction Operations ---

    @abstractmethod
    async def save_prediction(self, prediction: Prediction) -> Prediction:
        """Save a single prediction.

        Args:
            prediction: Prediction to save.

        Returns:
            Saved prediction.
        """
        pass

    @abstractmethod
    async def save_predictions_batch(
        self, predictions: list[Prediction]
    ) -> list[Prediction]:
        """Save multiple predictions in a batch.

        Args:
            predictions: List of predictions to save.

        Returns:
            List of saved predictions.
        """
        pass

    @abstractmethod
    async def get_predictions(
        self,
        model_id: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 1000,
        offset: int = 0,
    ) -> tuple[list[Prediction], int]:
        """Get predictions for a model within a time range.

        Args:
            model_id: Model identifier.
            start_time: Start of time range (inclusive).
            end_time: End of time range (exclusive).
            limit: Maximum predictions to return.
            offset: Number of predictions to skip.

        Returns:
            Tuple of (predictions list, total count).
        """
        pass

    @abstractmethod
    async def get_prediction_count(
        self,
        model_id: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> int:
        """Get count of predictions for a model.

        Args:
            model_id: Model identifier.
            start_time: Start of time range.
            end_time: End of time range.

        Returns:
            Number of predictions.
        """
        pass

    @abstractmethod
    async def delete_predictions(
        self,
        model_id: str,
        before: datetime | None = None,
    ) -> int:
        """Delete predictions for a model.

        Args:
            model_id: Model identifier.
            before: Delete predictions before this time (optional).

        Returns:
            Number of deleted predictions.
        """
        pass

    # --- Reference Dataset Operations ---

    @abstractmethod
    async def save_reference_dataset(
        self, dataset: ReferenceDataset
    ) -> ReferenceDataset:
        """Save a reference dataset.

        Args:
            dataset: Reference dataset to save.

        Returns:
            Saved reference dataset.
        """
        pass

    @abstractmethod
    async def get_reference_dataset(self, model_id: str) -> ReferenceDataset | None:
        """Get the latest reference dataset for a model.

        Args:
            model_id: Model identifier.

        Returns:
            Reference dataset if found, None otherwise.
        """
        pass

    @abstractmethod
    async def get_reference_dataset_by_id(
        self, dataset_id: str
    ) -> ReferenceDataset | None:
        """Get a reference dataset by its ID.

        Args:
            dataset_id: Dataset identifier.

        Returns:
            Reference dataset if found, None otherwise.
        """
        pass

    @abstractmethod
    async def list_reference_datasets(
        self,
        model_id: str,
        limit: int = 10,
    ) -> list[ReferenceDataset]:
        """List reference datasets for a model.

        Args:
            model_id: Model identifier.
            limit: Maximum datasets to return.

        Returns:
            List of reference datasets, newest first.
        """
        pass

    # --- Drift Report Operations ---

    @abstractmethod
    async def save_drift_report(self, report: DriftReport) -> DriftReport:
        """Save a drift report.

        Args:
            report: Drift report to save.

        Returns:
            Saved drift report.
        """
        pass

    @abstractmethod
    async def get_drift_report(self, report_id: str) -> DriftReport | None:
        """Get a drift report by ID.

        Args:
            report_id: Report identifier.

        Returns:
            Drift report if found, None otherwise.
        """
        pass

    @abstractmethod
    async def get_latest_drift_report(self, model_id: str) -> DriftReport | None:
        """Get the latest drift report for a model.

        Args:
            model_id: Model identifier.

        Returns:
            Latest drift report if found, None otherwise.
        """
        pass

    @abstractmethod
    async def list_drift_reports(
        self,
        model_id: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[DriftReport], int]:
        """List drift reports for a model.

        Args:
            model_id: Model identifier.
            start_time: Start of time range.
            end_time: End of time range.
            limit: Maximum reports to return.
            offset: Number of reports to skip.

        Returns:
            Tuple of (reports list, total count).
        """
        pass

    # --- Alert Operations ---

    @abstractmethod
    async def save_alert(self, alert: Alert) -> Alert:
        """Save an alert.

        Args:
            alert: Alert to save.

        Returns:
            Saved alert.
        """
        pass

    @abstractmethod
    async def get_alert(self, alert_id: str) -> Alert | None:
        """Get an alert by ID.

        Args:
            alert_id: Alert identifier.

        Returns:
            Alert if found, None otherwise.
        """
        pass

    @abstractmethod
    async def list_alerts(
        self,
        model_id: str | None = None,
        acknowledged: bool | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[Alert], int]:
        """List alerts with filtering.

        Args:
            model_id: Filter by model ID.
            acknowledged: Filter by acknowledgment status.
            start_time: Start of time range.
            end_time: End of time range.
            limit: Maximum alerts to return.
            offset: Number of alerts to skip.

        Returns:
            Tuple of (alerts list, total count).
        """
        pass

    @abstractmethod
    async def update_alert(self, alert: Alert) -> Alert:
        """Update an alert.

        Args:
            alert: Updated alert.

        Returns:
            Updated alert.
        """
        pass

    @abstractmethod
    async def get_recent_alert_count(
        self,
        model_id: str,
        window_minutes: int,
    ) -> int:
        """Get count of recent alerts for deduplication.

        Args:
            model_id: Model identifier.
            window_minutes: Time window in minutes.

        Returns:
            Number of alerts in the window.
        """
        pass

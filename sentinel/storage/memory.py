"""In-memory storage backend for testing."""

from datetime import datetime, timedelta

from sentinel.core.models import (
    Alert,
    DriftReport,
    ModelConfig,
    Prediction,
    ReferenceDataset,
)
from sentinel.storage.base import Storage


class MemoryStorage(Storage):
    """In-memory storage backend for testing and development."""

    def __init__(self) -> None:
        """Initialize empty storage."""
        self._models: dict[str, ModelConfig] = {}
        self._predictions: dict[str, list[Prediction]] = {}
        self._reference_datasets: dict[str, list[ReferenceDataset]] = {}
        self._drift_reports: dict[str, list[DriftReport]] = {}
        self._alerts: list[Alert] = []

    async def initialize(self) -> None:
        """Initialize storage (no-op for memory)."""
        pass

    async def close(self) -> None:
        """Close storage (no-op for memory)."""
        pass

    def clear(self) -> None:
        """Clear all stored data."""
        self._models.clear()
        self._predictions.clear()
        self._reference_datasets.clear()
        self._drift_reports.clear()
        self._alerts.clear()

    # --- Model Operations ---

    async def save_model(self, model: ModelConfig) -> ModelConfig:
        """Save a model configuration."""
        self._models[model.id] = model
        if model.id not in self._predictions:
            self._predictions[model.id] = []
        if model.id not in self._reference_datasets:
            self._reference_datasets[model.id] = []
        if model.id not in self._drift_reports:
            self._drift_reports[model.id] = []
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
        self, limit: int = 100, offset: int = 0
    ) -> tuple[list[ModelConfig], int]:
        """List all models with pagination."""
        models = sorted(
            self._models.values(),
            key=lambda m: m.created_at,
            reverse=True,
        )
        total = len(models)
        return models[offset : offset + limit], total

    async def delete_model(self, model_id: str) -> bool:
        """Delete a model and all associated data."""
        if model_id not in self._models:
            return False
        del self._models[model_id]
        self._predictions.pop(model_id, None)
        self._reference_datasets.pop(model_id, None)
        self._drift_reports.pop(model_id, None)
        self._alerts = [a for a in self._alerts if a.model_id != model_id]
        return True

    async def update_model(self, model: ModelConfig) -> ModelConfig:
        """Update a model configuration."""
        model.updated_at = datetime.utcnow()
        self._models[model.id] = model
        return model

    # --- Prediction Operations ---

    async def save_prediction(self, prediction: Prediction) -> Prediction:
        """Save a single prediction."""
        if prediction.model_id not in self._predictions:
            self._predictions[prediction.model_id] = []
        self._predictions[prediction.model_id].append(prediction)
        return prediction

    async def save_predictions_batch(
        self, predictions: list[Prediction]
    ) -> list[Prediction]:
        """Save multiple predictions in a batch."""
        for pred in predictions:
            await self.save_prediction(pred)
        return predictions

    async def get_predictions(
        self,
        model_id: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 1000,
        offset: int = 0,
    ) -> tuple[list[Prediction], int]:
        """Get predictions for a model within a time range."""
        predictions = self._predictions.get(model_id, [])

        # Filter by time range
        if start_time:
            predictions = [p for p in predictions if p.timestamp >= start_time]
        if end_time:
            predictions = [p for p in predictions if p.timestamp < end_time]

        # Sort by timestamp descending
        predictions = sorted(predictions, key=lambda p: p.timestamp, reverse=True)
        total = len(predictions)

        return predictions[offset : offset + limit], total

    async def get_prediction_count(
        self,
        model_id: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> int:
        """Get count of predictions for a model."""
        predictions = self._predictions.get(model_id, [])

        if start_time:
            predictions = [p for p in predictions if p.timestamp >= start_time]
        if end_time:
            predictions = [p for p in predictions if p.timestamp < end_time]

        return len(predictions)

    async def delete_predictions(
        self,
        model_id: str,
        before: datetime | None = None,
    ) -> int:
        """Delete predictions for a model."""
        if model_id not in self._predictions:
            return 0

        original_count = len(self._predictions[model_id])
        if before:
            self._predictions[model_id] = [
                p for p in self._predictions[model_id] if p.timestamp >= before
            ]
        else:
            self._predictions[model_id] = []

        return original_count - len(self._predictions[model_id])

    # --- Reference Dataset Operations ---

    async def save_reference_dataset(
        self, dataset: ReferenceDataset
    ) -> ReferenceDataset:
        """Save a reference dataset."""
        if dataset.model_id not in self._reference_datasets:
            self._reference_datasets[dataset.model_id] = []
        self._reference_datasets[dataset.model_id].append(dataset)
        return dataset

    async def get_reference_dataset(self, model_id: str) -> ReferenceDataset | None:
        """Get the latest reference dataset for a model."""
        datasets = self._reference_datasets.get(model_id, [])
        if not datasets:
            return None
        return max(datasets, key=lambda d: d.created_at)

    async def get_reference_dataset_by_id(
        self, dataset_id: str
    ) -> ReferenceDataset | None:
        """Get a reference dataset by its ID."""
        for datasets in self._reference_datasets.values():
            for dataset in datasets:
                if dataset.id == dataset_id:
                    return dataset
        return None

    async def list_reference_datasets(
        self,
        model_id: str,
        limit: int = 10,
    ) -> list[ReferenceDataset]:
        """List reference datasets for a model."""
        datasets = self._reference_datasets.get(model_id, [])
        datasets = sorted(datasets, key=lambda d: d.created_at, reverse=True)
        return datasets[:limit]

    # --- Drift Report Operations ---

    async def save_drift_report(self, report: DriftReport) -> DriftReport:
        """Save a drift report."""
        if report.model_id not in self._drift_reports:
            self._drift_reports[report.model_id] = []
        self._drift_reports[report.model_id].append(report)
        return report

    async def get_drift_report(self, report_id: str) -> DriftReport | None:
        """Get a drift report by ID."""
        for reports in self._drift_reports.values():
            for report in reports:
                if report.id == report_id:
                    return report
        return None

    async def get_latest_drift_report(self, model_id: str) -> DriftReport | None:
        """Get the latest drift report for a model."""
        reports = self._drift_reports.get(model_id, [])
        if not reports:
            return None
        return max(reports, key=lambda r: r.timestamp)

    async def list_drift_reports(
        self,
        model_id: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[DriftReport], int]:
        """List drift reports for a model."""
        reports = self._drift_reports.get(model_id, [])

        if start_time:
            reports = [r for r in reports if r.timestamp >= start_time]
        if end_time:
            reports = [r for r in reports if r.timestamp < end_time]

        reports = sorted(reports, key=lambda r: r.timestamp, reverse=True)
        total = len(reports)

        return reports[offset : offset + limit], total

    # --- Alert Operations ---

    async def save_alert(self, alert: Alert) -> Alert:
        """Save an alert."""
        self._alerts.append(alert)
        return alert

    async def get_alert(self, alert_id: str) -> Alert | None:
        """Get an alert by ID."""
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
        """List alerts with filtering."""
        alerts = self._alerts.copy()

        if model_id:
            alerts = [a for a in alerts if a.model_id == model_id]
        if acknowledged is not None:
            alerts = [a for a in alerts if a.acknowledged == acknowledged]
        if start_time:
            alerts = [a for a in alerts if a.timestamp >= start_time]
        if end_time:
            alerts = [a for a in alerts if a.timestamp < end_time]

        alerts = sorted(alerts, key=lambda a: a.timestamp, reverse=True)
        total = len(alerts)

        return alerts[offset : offset + limit], total

    async def update_alert(self, alert: Alert) -> Alert:
        """Update an alert."""
        for i, existing in enumerate(self._alerts):
            if existing.id == alert.id:
                self._alerts[i] = alert
                return alert
        return alert

    async def get_recent_alert_count(
        self,
        model_id: str,
        window_minutes: int,
    ) -> int:
        """Get count of recent alerts for deduplication."""
        cutoff = datetime.utcnow() - timedelta(minutes=window_minutes)
        return sum(
            1
            for a in self._alerts
            if a.model_id == model_id and a.timestamp >= cutoff
        )

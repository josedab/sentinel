"""Background metrics collector for Sentinel."""

import asyncio
import logging
from typing import TYPE_CHECKING

from sentinel.core.types import AlertSeverity, DriftStatus
from sentinel.metrics.registry import (
    ALERTS_TOTAL,
    DRIFT_SCORE,
    DRIFT_STATUS,
    MODELS_TOTAL,
    PREDICTIONS_TOTAL,
)

if TYPE_CHECKING:
    from sentinel.storage.base import Storage

logger = logging.getLogger(__name__)


# Drift status to numeric mapping
DRIFT_STATUS_MAP = {
    DriftStatus.NO_DRIFT: 0,
    DriftStatus.WARNING: 1,
    DriftStatus.CRITICAL: 2,
    DriftStatus.UNKNOWN: -1,
}


class MetricsCollector:
    """Background collector that updates Prometheus metrics from storage.

    Periodically queries the storage backend and updates Prometheus gauges
    with current values for models, drift scores, and alerts.
    """

    def __init__(
        self,
        storage: "Storage",
        collect_interval: float = 30.0,
    ) -> None:
        """Initialize the metrics collector.

        Args:
            storage: Storage backend to query.
            collect_interval: Seconds between metric collection runs.
        """
        self._storage = storage
        self._collect_interval = collect_interval
        self._task: asyncio.Task[None] | None = None
        self._running = False
        self._model_prediction_counts: dict[str, int] = {}

    @property
    def is_running(self) -> bool:
        """Check if collector is running."""
        return self._running

    async def start(self) -> None:
        """Start the background collection task."""
        if self._running:
            logger.warning("Metrics collector already running")
            return

        self._running = True
        self._task = asyncio.create_task(self._collection_loop())
        logger.info(
            f"Started metrics collector with {self._collect_interval}s interval"
        )

    async def stop(self) -> None:
        """Stop the background collection task."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        logger.info("Stopped metrics collector")

    async def _collection_loop(self) -> None:
        """Main collection loop."""
        while self._running:
            try:
                await self._collect_metrics()
            except Exception:
                logger.exception("Error collecting metrics")
            await asyncio.sleep(self._collect_interval)

    async def _collect_metrics(self) -> None:
        """Collect all metrics from storage."""
        await self._collect_model_metrics()
        await self._collect_alert_metrics()

    async def _collect_model_metrics(self) -> None:
        """Collect model-related metrics."""
        models, total = await self._storage.list_models(limit=1000)
        MODELS_TOTAL.set(total)

        for model in models:
            # Get prediction count
            prediction_count = await self._storage.get_prediction_count(model.id)

            # Calculate delta since last collection
            prev_count = self._model_prediction_counts.get(model.id, 0)
            if prediction_count > prev_count:
                delta = prediction_count - prev_count
                PREDICTIONS_TOTAL.labels(
                    model_id=model.id,
                    model_name=model.name,
                ).inc(delta)
            self._model_prediction_counts[model.id] = prediction_count

            # Get latest drift report
            drift_report = await self._storage.get_latest_drift_report(model.id)
            if drift_report:
                # Set overall drift status
                DRIFT_STATUS.labels(
                    model_id=model.id,
                    model_name=model.name,
                ).set(DRIFT_STATUS_MAP.get(drift_report.overall_status, 0))

                # Set per-feature drift scores
                for result in drift_report.feature_results:
                    DRIFT_SCORE.labels(
                        model_id=model.id,
                        model_name=model.name,
                        feature=result.feature_name,
                    ).set(result.drift_score)

    async def _collect_alert_metrics(self) -> None:
        """Collect alert-related metrics."""
        # Get alerts grouped by severity and acknowledgment status
        for severity in AlertSeverity:
            for acknowledged in [True, False]:
                alerts, count = await self._storage.list_alerts(
                    acknowledged=acknowledged,
                    limit=0,  # Just get count
                )
                # Use total from the response
                ALERTS_TOTAL.labels(
                    model_id="all",
                    severity=severity.value,
                    acknowledged=str(acknowledged).lower(),
                ).set(count)

    def increment_predictions(self, model_id: str, model_name: str, count: int = 1) -> None:
        """Increment prediction counter directly.

        Called by API endpoints when predictions are logged.

        Args:
            model_id: Model identifier.
            model_name: Model name.
            count: Number of predictions to add.
        """
        PREDICTIONS_TOTAL.labels(
            model_id=model_id,
            model_name=model_name,
        ).inc(count)

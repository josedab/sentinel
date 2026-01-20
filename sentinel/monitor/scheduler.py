"""Background monitoring scheduler."""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any, Callable, Coroutine

from sentinel.core.models import DriftReport, ModelConfig
from sentinel.monitor.data_monitor import DataMonitor
from sentinel.storage.base import Storage

logger = logging.getLogger(__name__)


class MonitoringScheduler:
    """Background scheduler for periodic drift monitoring.

    Runs drift checks at configured intervals and triggers
    callbacks when drift is detected.
    """

    def __init__(
        self,
        storage: Storage,
        on_drift_detected: Callable[
            [DriftReport], Coroutine[Any, Any, None]
        ] | None = None,
        on_check_complete: Callable[
            [DriftReport], Coroutine[Any, Any, None]
        ] | None = None,
    ) -> None:
        """Initialize scheduler.

        Args:
            storage: Storage backend for data access.
            on_drift_detected: Async callback when drift is detected.
            on_check_complete: Async callback after each check completes.
        """
        self.storage = storage
        self.on_drift_detected = on_drift_detected
        self.on_check_complete = on_check_complete

        self._monitors: dict[str, DataMonitor] = {}
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._running = False
        self._check_results: dict[str, DriftReport] = {}

    async def register_model(
        self,
        model_config: ModelConfig,
        reference_predictions: list[Any] | None = None,
    ) -> None:
        """Register a model for monitoring.

        Args:
            model_config: Model configuration.
            reference_predictions: Optional reference predictions to set.
        """
        monitor = DataMonitor(model_config, self.storage)

        if reference_predictions:
            monitor.set_reference_from_predictions(reference_predictions)
        else:
            # Try to load reference from storage
            ref_dataset = await self.storage.get_reference_dataset(model_config.id)
            if ref_dataset:
                monitor._feature_monitor.import_reference_dataset(ref_dataset)

        self._monitors[model_config.id] = monitor
        logger.info(f"Registered model {model_config.name} ({model_config.id})")

    async def unregister_model(self, model_id: str) -> None:
        """Unregister a model from monitoring.

        Args:
            model_id: ID of model to unregister.
        """
        if model_id in self._tasks:
            self._tasks[model_id].cancel()
            try:
                await self._tasks[model_id]
            except asyncio.CancelledError:
                pass
            del self._tasks[model_id]

        if model_id in self._monitors:
            del self._monitors[model_id]

        logger.info(f"Unregistered model {model_id}")

    async def start(self) -> None:
        """Start the scheduler and begin monitoring all registered models."""
        if self._running:
            logger.warning("Scheduler already running")
            return

        self._running = True
        logger.info("Starting monitoring scheduler")

        # Load all models from storage
        models, _ = await self.storage.list_models()
        for model in models:
            if model.id not in self._monitors:
                await self.register_model(model)

        # Start monitoring tasks
        for model_id, monitor in self._monitors.items():
            task = asyncio.create_task(
                self._monitor_loop(model_id, monitor),
                name=f"monitor_{model_id}",
            )
            self._tasks[model_id] = task

    async def stop(self) -> None:
        """Stop all monitoring tasks."""
        self._running = False
        logger.info("Stopping monitoring scheduler")

        for task in self._tasks.values():
            task.cancel()

        await asyncio.gather(*self._tasks.values(), return_exceptions=True)
        self._tasks.clear()

    async def _monitor_loop(
        self,
        model_id: str,
        monitor: DataMonitor,
    ) -> None:
        """Main monitoring loop for a single model.

        Args:
            model_id: Model ID being monitored.
            monitor: DataMonitor instance.
        """
        interval_seconds = monitor.model_config.drift_check_interval_minutes * 60

        while self._running:
            try:
                logger.debug(f"Running drift check for model {model_id}")

                # Calculate time window
                end_time = datetime.utcnow()
                start_time = end_time - timedelta(
                    minutes=monitor.model_config.drift_check_interval_minutes
                )

                # Run drift check
                report = await monitor.check_drift(
                    start_time=start_time,
                    end_time=end_time,
                )

                self._check_results[model_id] = report

                # Trigger callbacks
                if self.on_check_complete:
                    await self.on_check_complete(report)

                if report.overall_status.is_drifted and self.on_drift_detected:
                    await self.on_drift_detected(report)

                logger.info(
                    f"Drift check complete for {model_id}: "
                    f"status={report.overall_status.value}, "
                    f"score={report.overall_score:.4f}"
                )

            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.error(f"Error in drift check for {model_id}: {e}")

            await asyncio.sleep(interval_seconds)

    async def run_check_now(self, model_id: str) -> DriftReport | None:
        """Run an immediate drift check for a model.

        Args:
            model_id: Model ID to check.

        Returns:
            DriftReport if successful, None otherwise.
        """
        if model_id not in self._monitors:
            logger.error(f"Model {model_id} not registered")
            return None

        monitor = self._monitors[model_id]
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(
            minutes=monitor.model_config.drift_check_interval_minutes
        )

        try:
            report = await monitor.check_drift(
                start_time=start_time,
                end_time=end_time,
            )
            self._check_results[model_id] = report
            return report
        except Exception as e:
            logger.error(f"Error in manual drift check for {model_id}: {e}")
            return None

    def get_latest_result(self, model_id: str) -> DriftReport | None:
        """Get the latest drift check result for a model.

        Args:
            model_id: Model ID.

        Returns:
            Latest DriftReport or None.
        """
        return self._check_results.get(model_id)

    def get_all_results(self) -> dict[str, DriftReport]:
        """Get all latest drift check results.

        Returns:
            Dict mapping model IDs to their latest reports.
        """
        return self._check_results.copy()

    @property
    def is_running(self) -> bool:
        """Check if scheduler is running."""
        return self._running

    @property
    def monitored_models(self) -> list[str]:
        """Get list of monitored model IDs."""
        return list(self._monitors.keys())

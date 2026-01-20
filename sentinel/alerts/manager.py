"""Alert manager for routing and deduplication."""

import logging
from datetime import datetime, timedelta
from typing import Any

from sentinel.alerts.base import AlertChannel
from sentinel.core.models import Alert, DriftReport
from sentinel.core.types import AlertSeverity, DriftStatus
from sentinel.storage.base import Storage

logger = logging.getLogger(__name__)


class AlertManager:
    """Manager for alert routing, deduplication, and delivery.

    Handles:
    - Alert creation from drift reports
    - Deduplication within configurable windows
    - Routing to multiple channels
    - Rate limiting
    """

    def __init__(
        self,
        storage: Storage,
        deduplication_window_minutes: int = 60,
        max_alerts_per_hour: int = 100,
    ) -> None:
        """Initialize alert manager.

        Args:
            storage: Storage backend for alert persistence.
            deduplication_window_minutes: Window for deduplication.
            max_alerts_per_hour: Maximum alerts per hour per model.
        """
        self.storage = storage
        self.deduplication_window = deduplication_window_minutes
        self.max_alerts_per_hour = max_alerts_per_hour

        self._channels: dict[str, AlertChannel] = {}
        self._model_channels: dict[str, list[str]] = {}

    def register_channel(self, name: str, channel: AlertChannel) -> None:
        """Register an alert channel.

        Args:
            name: Channel name.
            channel: AlertChannel instance.
        """
        self._channels[name] = channel
        logger.info(f"Registered alert channel: {name}")

    def unregister_channel(self, name: str) -> None:
        """Unregister an alert channel.

        Args:
            name: Channel name.
        """
        if name in self._channels:
            del self._channels[name]
            logger.info(f"Unregistered alert channel: {name}")

    def set_model_channels(self, model_id: str, channel_names: list[str]) -> None:
        """Set which channels a model's alerts should go to.

        Args:
            model_id: Model identifier.
            channel_names: List of channel names.
        """
        self._model_channels[model_id] = channel_names

    async def create_alert_from_report(
        self,
        report: DriftReport,
        model_name: str | None = None,
    ) -> Alert | None:
        """Create an alert from a drift report.

        Args:
            report: Drift report to create alert from.
            model_name: Optional model name for message.

        Returns:
            Created alert, or None if deduplicated/rate-limited.
        """
        # Skip if no drift
        if report.overall_status == DriftStatus.NO_DRIFT:
            return None

        # Check rate limiting
        if await self._is_rate_limited(report.model_id):
            logger.warning(f"Rate limit exceeded for model {report.model_id}")
            return None

        # Check deduplication
        if await self._is_duplicate(report.model_id):
            logger.debug(f"Alert deduplicated for model {report.model_id}")
            return None

        # Determine severity
        severity = AlertSeverity.from_drift_status(report.overall_status)

        # Build alert
        title = self._build_title(report, model_name)
        message = self._build_message(report)

        alert = Alert(
            model_id=report.model_id,
            severity=severity,
            title=title,
            message=message,
            drift_report_id=report.id,
            metadata={
                "overall_score": report.overall_score,
                "n_drifted_features": len(report.drifted_features),
                "drifted_features": report.drifted_features[:10],  # Limit size
            },
        )

        # Save alert
        await self.storage.save_alert(alert)
        logger.info(f"Created alert {alert.id} for model {report.model_id}")

        return alert

    async def send_alert(
        self,
        alert: Alert,
        channel_names: list[str] | None = None,
    ) -> dict[str, bool]:
        """Send alert to specified channels.

        Args:
            alert: Alert to send.
            channel_names: Channels to send to (uses model config if not specified).

        Returns:
            Dict mapping channel names to success status.
        """
        # Determine channels
        channels = channel_names or self._model_channels.get(alert.model_id, [])

        if not channels:
            # Use all channels if none specified
            channels = list(self._channels.keys())

        results = {}

        for channel_name in channels:
            if channel_name not in self._channels:
                logger.warning(f"Channel not found: {channel_name}")
                results[channel_name] = False
                continue

            channel = self._channels[channel_name]
            try:
                success = await channel.send(alert)
                results[channel_name] = success
            except Exception as e:
                logger.error(f"Failed to send to {channel_name}: {e}")
                results[channel_name] = False

        return results

    async def process_drift_report(
        self,
        report: DriftReport,
        model_name: str | None = None,
    ) -> tuple[Alert | None, dict[str, bool]]:
        """Process a drift report: create alert and send notifications.

        Args:
            report: Drift report to process.
            model_name: Optional model name.

        Returns:
            Tuple of (created alert, send results).
        """
        alert = await self.create_alert_from_report(report, model_name)

        if alert is None:
            return None, {}

        results = await self.send_alert(alert)
        return alert, results

    async def _is_rate_limited(self, model_id: str) -> bool:
        """Check if model is rate limited.

        Args:
            model_id: Model identifier.

        Returns:
            True if rate limited.
        """
        count = await self.storage.get_recent_alert_count(model_id, 60)
        return count >= self.max_alerts_per_hour

    async def _is_duplicate(self, model_id: str) -> bool:
        """Check if alert would be a duplicate.

        Args:
            model_id: Model identifier.

        Returns:
            True if duplicate.
        """
        count = await self.storage.get_recent_alert_count(
            model_id, self.deduplication_window
        )
        return count > 0

    def _build_title(
        self,
        report: DriftReport,
        model_name: str | None = None,
    ) -> str:
        """Build alert title."""
        name = model_name or report.model_id
        status = report.overall_status.value.replace("_", " ").title()
        return f"Drift Detected: {name} ({status})"

    def _build_message(self, report: DriftReport) -> str:
        """Build alert message."""
        lines = [
            f"Drift detected in model {report.model_id}",
            f"Overall Score: {report.overall_score:.4f}",
            f"Status: {report.overall_status.value}",
            "",
        ]

        if report.drifted_features:
            lines.append(f"Drifted Features ({len(report.drifted_features)}):")
            for feature in report.drifted_features[:5]:
                lines.append(f"  - {feature}")
            if len(report.drifted_features) > 5:
                lines.append(f"  ... and {len(report.drifted_features) - 5} more")
            lines.append("")

        if report.critical_features:
            lines.append(f"Critical Features: {', '.join(report.critical_features[:5])}")

        lines.append(f"Time Period: {report.current_start.isoformat()} to {report.current_end.isoformat()}")
        lines.append(f"Samples Analyzed: {report.n_current}")

        return "\n".join(lines)

    def get_channel_status(self) -> dict[str, dict[str, Any]]:
        """Get status of all channels.

        Returns:
            Dict mapping channel names to their configuration.
        """
        return {
            name: channel.get_config()
            for name, channel in self._channels.items()
        }

    async def test_all_channels(self) -> dict[str, bool]:
        """Test all registered channels.

        Returns:
            Dict mapping channel names to test results.
        """
        results = {}
        for name, channel in self._channels.items():
            try:
                results[name] = await channel.test_connection()
            except Exception as e:
                logger.error(f"Channel test failed for {name}: {e}")
                results[name] = False
        return results

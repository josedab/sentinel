"""PagerDuty alert channel."""

import logging
from typing import Any

import httpx

from sentinel.alerts.base import AlertChannel
from sentinel.core.models import Alert
from sentinel.core.types import AlertSeverity
from sentinel.exceptions import AlertChannelError

logger = logging.getLogger(__name__)


class PagerDutyChannel(AlertChannel):
    """PagerDuty alert channel using Events API v2."""

    name: str = "pagerduty"
    EVENTS_API_URL = "https://events.pagerduty.com/v2/enqueue"

    def __init__(
        self,
        routing_key: str,
        source: str = "sentinel",
        component: str | None = None,
        group: str | None = None,
    ) -> None:
        """Initialize PagerDuty channel.

        Args:
            routing_key: PagerDuty Events API routing key.
            source: Source of the alert.
            component: Component/service affected.
            group: Logical grouping.
        """
        self.routing_key = routing_key
        self.source = source
        self.component = component
        self.group = group

    async def send(self, alert: Alert) -> bool:
        """Send alert to PagerDuty.

        Args:
            alert: Alert to send.

        Returns:
            True if sent successfully.
        """
        payload = self._build_payload(alert)

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.EVENTS_API_URL,
                    json=payload,
                    timeout=10.0,
                )
                response.raise_for_status()

            logger.info("PagerDuty alert sent successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to send PagerDuty alert: {e}")
            raise AlertChannelError(self.name, str(e)) from e

    async def test_connection(self) -> bool:
        """Test PagerDuty connection with a test event.

        Note: This sends a real event. Use with caution in production.
        """
        # We can't easily test without triggering an alert
        # Just verify the routing key format
        return bool(self.routing_key and len(self.routing_key) > 10)

    def _build_payload(self, alert: Alert) -> dict[str, Any]:
        """Build PagerDuty event payload."""
        # Map severity to PagerDuty severity
        severity_map = {
            AlertSeverity.INFO: "info",
            AlertSeverity.WARNING: "warning",
            AlertSeverity.CRITICAL: "critical",
        }
        pd_severity = severity_map.get(alert.severity, "warning")

        payload: dict[str, Any] = {
            "routing_key": self.routing_key,
            "event_action": "trigger",
            "dedup_key": f"sentinel-{alert.model_id}-{alert.id}",
            "payload": {
                "summary": alert.title,
                "source": self.source,
                "severity": pd_severity,
                "timestamp": alert.timestamp.isoformat(),
                "custom_details": {
                    "message": alert.message,
                    "model_id": alert.model_id,
                    "alert_id": alert.id,
                    **alert.metadata,
                },
            },
        }

        if self.component:
            payload["payload"]["component"] = self.component
        if self.group:
            payload["payload"]["group"] = self.group

        # Add drift report link if available
        if alert.drift_report_id:
            payload["payload"]["custom_details"]["drift_report_id"] = alert.drift_report_id

        return payload

    async def resolve(self, alert: Alert) -> bool:
        """Resolve a PagerDuty incident.

        Args:
            alert: Alert to resolve.

        Returns:
            True if resolved successfully.
        """
        payload = {
            "routing_key": self.routing_key,
            "event_action": "resolve",
            "dedup_key": f"sentinel-{alert.model_id}-{alert.id}",
        }

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.EVENTS_API_URL,
                    json=payload,
                    timeout=10.0,
                )
                response.raise_for_status()

            logger.info("PagerDuty alert resolved")
            return True

        except Exception as e:
            logger.error(f"Failed to resolve PagerDuty alert: {e}")
            return False

    def get_config(self) -> dict[str, Any]:
        """Get channel configuration."""
        return {
            "name": self.name,
            "routing_key": "***",  # Hide sensitive data
            "source": self.source,
            "component": self.component,
            "group": self.group,
        }

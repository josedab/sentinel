"""Generic webhook alert channel."""

import logging
from typing import Any

import httpx

from sentinel.alerts.base import AlertChannel
from sentinel.core.models import Alert
from sentinel.exceptions import AlertChannelError

logger = logging.getLogger(__name__)


class WebhookChannel(AlertChannel):
    """Generic webhook alert channel.

    Sends alerts as JSON POST requests to a configurable URL.
    """

    name: str = "webhook"

    def __init__(
        self,
        url: str,
        headers: dict[str, str] | None = None,
        timeout: float = 10.0,
        include_metadata: bool = True,
    ) -> None:
        """Initialize webhook channel.

        Args:
            url: Webhook URL to POST to.
            headers: Optional HTTP headers.
            timeout: Request timeout in seconds.
            include_metadata: Include alert metadata in payload.
        """
        self.url = url
        self.headers = headers or {}
        self.timeout = timeout
        self.include_metadata = include_metadata

    async def send(self, alert: Alert) -> bool:
        """Send alert to webhook.

        Args:
            alert: Alert to send.

        Returns:
            True if sent successfully.
        """
        payload = self._build_payload(alert)

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.url,
                    json=payload,
                    headers=self.headers,
                    timeout=self.timeout,
                )
                response.raise_for_status()

            logger.info(f"Webhook alert sent to {self.url}")
            return True

        except Exception as e:
            logger.error(f"Failed to send webhook alert: {e}")
            raise AlertChannelError(self.name, str(e)) from e

    async def test_connection(self) -> bool:
        """Test webhook connection."""
        try:
            async with httpx.AsyncClient() as client:
                # Try a HEAD request first
                try:
                    response = await client.head(
                        self.url,
                        headers=self.headers,
                        timeout=5.0,
                    )
                    return response.status_code < 500
                except httpx.HTTPStatusError:
                    # Some endpoints don't support HEAD
                    return True
        except Exception as e:
            logger.error(f"Webhook connection test failed: {e}")
            return False

    def _build_payload(self, alert: Alert) -> dict[str, Any]:
        """Build webhook payload."""
        payload: dict[str, Any] = {
            "event_type": "sentinel.drift.alert",
            "alert": {
                "id": alert.id,
                "model_id": alert.model_id,
                "severity": alert.severity.value,
                "title": alert.title,
                "message": alert.message,
                "timestamp": alert.timestamp.isoformat(),
                "drift_report_id": alert.drift_report_id,
                "acknowledged": alert.acknowledged,
            },
        }

        if self.include_metadata and alert.metadata:
            payload["alert"]["metadata"] = alert.metadata

        return payload

    def get_config(self) -> dict[str, Any]:
        """Get channel configuration."""
        return {
            "name": self.name,
            "url": self.url,
            "include_metadata": self.include_metadata,
        }

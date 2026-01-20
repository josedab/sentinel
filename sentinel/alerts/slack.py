"""Slack alert channel using webhooks."""

import logging
from typing import Any

import httpx

from sentinel.alerts.base import AlertChannel
from sentinel.core.models import Alert
from sentinel.exceptions import AlertChannelError

logger = logging.getLogger(__name__)


class SlackChannel(AlertChannel):
    """Slack alert channel using incoming webhooks."""

    name: str = "slack"

    def __init__(
        self,
        webhook_url: str,
        channel: str | None = None,
        username: str = "Sentinel",
        icon_emoji: str = ":warning:",
    ) -> None:
        """Initialize Slack channel.

        Args:
            webhook_url: Slack incoming webhook URL.
            channel: Override channel (optional).
            username: Bot username.
            icon_emoji: Bot icon emoji.
        """
        self.webhook_url = webhook_url
        self.channel = channel
        self.username = username
        self.icon_emoji = icon_emoji

    async def send(self, alert: Alert) -> bool:
        """Send alert to Slack.

        Args:
            alert: Alert to send.

        Returns:
            True if sent successfully.
        """
        payload = self._build_payload(alert)

        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.webhook_url,
                    json=payload,
                    timeout=10.0,
                )
                response.raise_for_status()

            logger.info("Slack alert sent successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to send Slack alert: {e}")
            raise AlertChannelError(self.name, str(e)) from e

    async def test_connection(self) -> bool:
        """Test Slack webhook connection."""
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    self.webhook_url,
                    json={"text": "Sentinel connection test"},
                    timeout=10.0,
                )
                return response.status_code == 200
        except Exception as e:
            logger.error(f"Slack connection test failed: {e}")
            return False

    def _build_payload(self, alert: Alert) -> dict[str, Any]:
        """Build Slack message payload."""
        severity_colors = {
            "info": "#17a2b8",
            "warning": "#ffc107",
            "critical": "#dc3545",
        }
        color = severity_colors.get(alert.severity.value, "#6c757d")

        severity_emojis = {
            "info": ":information_source:",
            "warning": ":warning:",
            "critical": ":rotating_light:",
        }
        emoji = severity_emojis.get(alert.severity.value, ":bell:")

        payload: dict[str, Any] = {
            "username": self.username,
            "icon_emoji": self.icon_emoji,
            "attachments": [
                {
                    "color": color,
                    "blocks": [
                        {
                            "type": "header",
                            "text": {
                                "type": "plain_text",
                                "text": f"{emoji} {alert.title}",
                                "emoji": True,
                            },
                        },
                        {
                            "type": "section",
                            "text": {
                                "type": "mrkdwn",
                                "text": alert.message,
                            },
                        },
                        {
                            "type": "context",
                            "elements": [
                                {
                                    "type": "mrkdwn",
                                    "text": f"*Model:* {alert.model_id}",
                                },
                                {
                                    "type": "mrkdwn",
                                    "text": f"*Severity:* {alert.severity.value.upper()}",
                                },
                                {
                                    "type": "mrkdwn",
                                    "text": f"*Time:* {alert.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}",
                                },
                            ],
                        },
                    ],
                }
            ],
        }

        if self.channel:
            payload["channel"] = self.channel

        return payload

    def get_config(self) -> dict[str, Any]:
        """Get channel configuration."""
        return {
            "name": self.name,
            "webhook_url": "***",  # Hide sensitive data
            "channel": self.channel,
            "username": self.username,
        }

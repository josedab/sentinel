"""Tests for Slack alert channel."""

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sentinel.alerts.slack import SlackChannel
from sentinel.core.models import Alert
from sentinel.core.types import AlertSeverity
from sentinel.exceptions import AlertChannelError


@pytest.fixture
def alert() -> Alert:
    """Create a sample alert."""
    return Alert(
        model_id="test-model-123",
        severity=AlertSeverity.WARNING,
        title="Test Alert",
        message="This is a test alert message",
        drift_report_id="report-456",
        metadata={"score": 0.15},
    )


@pytest.fixture
def critical_alert() -> Alert:
    """Create a critical alert."""
    return Alert(
        model_id="test-model-123",
        severity=AlertSeverity.CRITICAL,
        title="Critical Alert",
        message="This is a critical alert",
    )


class TestSlackChannel:
    """Tests for SlackChannel class."""

    def test_init(self) -> None:
        """Test channel initialization."""
        channel = SlackChannel(
            webhook_url="https://hooks.slack.com/test",
            channel="#alerts",
            username="TestBot",
            icon_emoji=":robot:",
        )

        assert channel.webhook_url == "https://hooks.slack.com/test"
        assert channel.channel == "#alerts"
        assert channel.username == "TestBot"
        assert channel.icon_emoji == ":robot:"

    def test_init_defaults(self) -> None:
        """Test channel initialization with defaults."""
        channel = SlackChannel(webhook_url="https://hooks.slack.com/test")

        assert channel.channel is None
        assert channel.username == "Sentinel"
        assert channel.icon_emoji == ":warning:"

    @pytest.mark.asyncio
    async def test_send_success(self, alert: Alert) -> None:
        """Test successful alert sending."""
        channel = SlackChannel(webhook_url="https://hooks.slack.com/test")

        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.post = AsyncMock(return_value=mock_response)

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client_class.return_value.__aexit__.return_value = None

            result = await channel.send(alert)

            assert result is True
            mock_client.post.assert_called_once()
            call_args = mock_client.post.call_args
            assert call_args[0][0] == "https://hooks.slack.com/test"
            assert "json" in call_args[1]

    @pytest.mark.asyncio
    async def test_send_failure(self, alert: Alert) -> None:
        """Test alert sending failure."""
        channel = SlackChannel(webhook_url="https://hooks.slack.com/test")

        mock_client = AsyncMock()
        mock_client.post = AsyncMock(side_effect=Exception("Connection failed"))

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client_class.return_value.__aexit__.return_value = None

            with pytest.raises(AlertChannelError) as exc_info:
                await channel.send(alert)

            assert "slack" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_test_connection_success(self) -> None:
        """Test successful connection test."""
        channel = SlackChannel(webhook_url="https://hooks.slack.com/test")

        mock_response = MagicMock()
        mock_response.status_code = 200

        mock_client = AsyncMock()
        mock_client.post = AsyncMock(return_value=mock_response)

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client_class.return_value.__aexit__.return_value = None

            result = await channel.test_connection()

            assert result is True

    @pytest.mark.asyncio
    async def test_test_connection_failure(self) -> None:
        """Test failed connection test."""
        channel = SlackChannel(webhook_url="https://hooks.slack.com/test")

        mock_client = AsyncMock()
        mock_client.post = AsyncMock(side_effect=Exception("Connection failed"))

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client_class.return_value.__aexit__.return_value = None

            result = await channel.test_connection()

            assert result is False

    def test_build_payload_warning(self, alert: Alert) -> None:
        """Test building payload for warning alert."""
        channel = SlackChannel(webhook_url="https://hooks.slack.com/test")

        payload = channel._build_payload(alert)

        assert payload["username"] == "Sentinel"
        assert "attachments" in payload
        assert len(payload["attachments"]) == 1

        attachment = payload["attachments"][0]
        assert attachment["color"] == "#ffc107"  # Warning color
        assert "blocks" in attachment

    def test_build_payload_critical(self, critical_alert: Alert) -> None:
        """Test building payload for critical alert."""
        channel = SlackChannel(webhook_url="https://hooks.slack.com/test")

        payload = channel._build_payload(critical_alert)

        attachment = payload["attachments"][0]
        assert attachment["color"] == "#dc3545"  # Critical color

    def test_build_payload_with_channel(self, alert: Alert) -> None:
        """Test building payload with override channel."""
        channel = SlackChannel(
            webhook_url="https://hooks.slack.com/test",
            channel="#custom-channel",
        )

        payload = channel._build_payload(alert)

        assert payload["channel"] == "#custom-channel"

    def test_get_config(self) -> None:
        """Test getting channel configuration."""
        channel = SlackChannel(
            webhook_url="https://hooks.slack.com/secret",
            channel="#alerts",
            username="Bot",
        )

        config = channel.get_config()

        assert config["name"] == "slack"
        assert config["webhook_url"] == "***"  # Should be hidden
        assert config["channel"] == "#alerts"
        assert config["username"] == "Bot"

    def test_name_attribute(self) -> None:
        """Test channel name attribute."""
        channel = SlackChannel(webhook_url="https://hooks.slack.com/test")

        assert channel.name == "slack"

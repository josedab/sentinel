"""Tests for Webhook alert channel."""

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from sentinel.alerts.webhook import WebhookChannel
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
        metadata={"score": 0.15, "features": ["age", "income"]},
    )


class TestWebhookChannel:
    """Tests for WebhookChannel class."""

    def test_init(self) -> None:
        """Test channel initialization."""
        channel = WebhookChannel(
            url="https://example.com/webhook",
            headers={"Authorization": "Bearer token"},
            timeout=15.0,
            include_metadata=True,
        )

        assert channel.url == "https://example.com/webhook"
        assert channel.headers == {"Authorization": "Bearer token"}
        assert channel.timeout == 15.0
        assert channel.include_metadata is True

    def test_init_defaults(self) -> None:
        """Test channel initialization with defaults."""
        channel = WebhookChannel(url="https://example.com/webhook")

        assert channel.headers == {}
        assert channel.timeout == 10.0
        assert channel.include_metadata is True

    @pytest.mark.asyncio
    async def test_send_success(self, alert: Alert) -> None:
        """Test successful webhook send."""
        channel = WebhookChannel(url="https://example.com/webhook")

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
            assert call_args[0][0] == "https://example.com/webhook"

    @pytest.mark.asyncio
    async def test_send_failure(self, alert: Alert) -> None:
        """Test webhook send failure."""
        channel = WebhookChannel(url="https://example.com/webhook")

        mock_client = AsyncMock()
        mock_client.post = AsyncMock(side_effect=Exception("Connection failed"))

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client_class.return_value.__aexit__.return_value = None

            with pytest.raises(AlertChannelError) as exc_info:
                await channel.send(alert)

            assert "webhook" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_send_with_headers(self, alert: Alert) -> None:
        """Test webhook send with custom headers."""
        channel = WebhookChannel(
            url="https://example.com/webhook",
            headers={"Authorization": "Bearer token", "X-Custom": "value"},
        )

        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.post = AsyncMock(return_value=mock_response)

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client_class.return_value.__aexit__.return_value = None

            await channel.send(alert)

            call_kwargs = mock_client.post.call_args[1]
            assert call_kwargs["headers"] == {
                "Authorization": "Bearer token",
                "X-Custom": "value",
            }

    @pytest.mark.asyncio
    async def test_test_connection_success(self) -> None:
        """Test successful connection test."""
        channel = WebhookChannel(url="https://example.com/webhook")

        mock_response = MagicMock()
        mock_response.status_code = 200

        mock_client = AsyncMock()
        mock_client.head = AsyncMock(return_value=mock_response)

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client_class.return_value.__aexit__.return_value = None

            result = await channel.test_connection()

            assert result is True

    @pytest.mark.asyncio
    async def test_test_connection_head_not_supported(self) -> None:
        """Test connection test when HEAD is not supported."""
        channel = WebhookChannel(url="https://example.com/webhook")

        mock_client = AsyncMock()
        mock_client.head = AsyncMock(
            side_effect=httpx.HTTPStatusError(
                "Method not allowed",
                request=MagicMock(),
                response=MagicMock(status_code=405),
            )
        )

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client_class.return_value.__aexit__.return_value = None

            result = await channel.test_connection()

            # Should return True since the endpoint exists
            assert result is True

    @pytest.mark.asyncio
    async def test_test_connection_failure(self) -> None:
        """Test failed connection test."""
        channel = WebhookChannel(url="https://example.com/webhook")

        mock_client = AsyncMock()
        mock_client.head = AsyncMock(side_effect=Exception("Connection failed"))

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client_class.return_value.__aenter__.return_value = mock_client
            mock_client_class.return_value.__aexit__.return_value = None

            result = await channel.test_connection()

            assert result is False

    def test_build_payload_with_metadata(self, alert: Alert) -> None:
        """Test payload building with metadata."""
        channel = WebhookChannel(
            url="https://example.com/webhook",
            include_metadata=True,
        )

        payload = channel._build_payload(alert)

        assert payload["event_type"] == "sentinel.drift.alert"
        assert payload["alert"]["id"] == alert.id
        assert payload["alert"]["model_id"] == alert.model_id
        assert payload["alert"]["severity"] == "warning"
        assert payload["alert"]["title"] == alert.title
        assert payload["alert"]["message"] == alert.message
        assert payload["alert"]["metadata"] == alert.metadata

    def test_build_payload_without_metadata(self, alert: Alert) -> None:
        """Test payload building without metadata."""
        channel = WebhookChannel(
            url="https://example.com/webhook",
            include_metadata=False,
        )

        payload = channel._build_payload(alert)

        assert "metadata" not in payload["alert"]

    def test_build_payload_no_metadata_on_alert(self) -> None:
        """Test payload building when alert has no metadata."""
        alert = Alert(
            model_id="test-model",
            severity=AlertSeverity.WARNING,
            title="Test",
            message="Test message",
            metadata={},
        )
        channel = WebhookChannel(
            url="https://example.com/webhook",
            include_metadata=True,
        )

        payload = channel._build_payload(alert)

        # Empty metadata should not be included
        assert "metadata" not in payload["alert"] or payload["alert"]["metadata"] == {}

    def test_get_config(self) -> None:
        """Test getting channel configuration."""
        channel = WebhookChannel(
            url="https://example.com/webhook",
            include_metadata=True,
        )

        config = channel.get_config()

        assert config["name"] == "webhook"
        assert config["url"] == "https://example.com/webhook"
        assert config["include_metadata"] is True

    def test_name_attribute(self) -> None:
        """Test channel name attribute."""
        channel = WebhookChannel(url="https://example.com/webhook")

        assert channel.name == "webhook"

    @pytest.mark.asyncio
    async def test_send_with_custom_timeout(self, alert: Alert) -> None:
        """Test webhook send with custom timeout."""
        channel = WebhookChannel(
            url="https://example.com/webhook",
            timeout=30.0,
        )

        with patch("sentinel.alerts.webhook.httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_response = MagicMock()
            mock_response.raise_for_status = MagicMock()
            mock_client.post = AsyncMock(return_value=mock_response)
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock()
            mock_client_class.return_value = mock_client

            await channel.send(alert)

            call_kwargs = mock_client.post.call_args[1]
            assert call_kwargs["timeout"] == 30.0

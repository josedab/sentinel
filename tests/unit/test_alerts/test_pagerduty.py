"""Tests for PagerDuty alert channel."""

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sentinel.alerts.pagerduty import PagerDutyChannel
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


@pytest.fixture
def info_alert() -> Alert:
    """Create an info alert."""
    return Alert(
        model_id="test-model-123",
        severity=AlertSeverity.INFO,
        title="Info Alert",
        message="This is an info alert",
    )


class TestPagerDutyChannel:
    """Tests for PagerDutyChannel class."""

    def test_init(self) -> None:
        """Test channel initialization."""
        channel = PagerDutyChannel(
            routing_key="test-routing-key-12345",
            source="test-source",
            component="test-component",
            group="test-group",
        )

        assert channel.routing_key == "test-routing-key-12345"
        assert channel.source == "test-source"
        assert channel.component == "test-component"
        assert channel.group == "test-group"

    def test_init_defaults(self) -> None:
        """Test channel initialization with defaults."""
        channel = PagerDutyChannel(routing_key="test-routing-key-12345")

        assert channel.source == "sentinel"
        assert channel.component is None
        assert channel.group is None

    def test_name_attribute(self) -> None:
        """Test channel name attribute."""
        channel = PagerDutyChannel(routing_key="test-routing-key-12345")

        assert channel.name == "pagerduty"

    @pytest.mark.asyncio
    async def test_send_success(self, alert: Alert) -> None:
        """Test successful alert sending."""
        channel = PagerDutyChannel(routing_key="test-routing-key-12345")

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_response = MagicMock()
            mock_response.raise_for_status = MagicMock()
            mock_client.post = AsyncMock(return_value=mock_response)
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock()
            mock_client_class.return_value = mock_client

            result = await channel.send(alert)

            assert result is True
            mock_client.post.assert_called_once()
            call_args = mock_client.post.call_args
            assert call_args[0][0] == PagerDutyChannel.EVENTS_API_URL
            assert "json" in call_args[1]

    @pytest.mark.asyncio
    async def test_send_failure(self, alert: Alert) -> None:
        """Test alert sending failure."""
        channel = PagerDutyChannel(routing_key="test-routing-key-12345")

        with patch.object(channel, "_build_payload") as mock_build:
            mock_build.return_value = {"test": "payload"}

            with patch("sentinel.alerts.pagerduty.httpx") as mock_httpx:
                mock_client = AsyncMock()
                mock_client.post.side_effect = Exception("Connection failed")
                mock_httpx.AsyncClient.return_value.__aenter__.return_value = mock_client

                with pytest.raises(AlertChannelError) as exc_info:
                    await channel.send(alert)

                assert "pagerduty" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_test_connection_valid_key(self) -> None:
        """Test connection test with valid routing key."""
        channel = PagerDutyChannel(routing_key="valid-routing-key-12345")

        result = await channel.test_connection()

        assert result is True

    @pytest.mark.asyncio
    async def test_test_connection_invalid_key(self) -> None:
        """Test connection test with invalid routing key."""
        channel = PagerDutyChannel(routing_key="short")

        result = await channel.test_connection()

        assert result is False

    @pytest.mark.asyncio
    async def test_test_connection_empty_key(self) -> None:
        """Test connection test with empty routing key."""
        channel = PagerDutyChannel(routing_key="")

        result = await channel.test_connection()

        assert result is False

    def test_build_payload_warning(self, alert: Alert) -> None:
        """Test building payload for warning alert."""
        channel = PagerDutyChannel(routing_key="test-routing-key-12345")

        payload = channel._build_payload(alert)

        assert payload["routing_key"] == "test-routing-key-12345"
        assert payload["event_action"] == "trigger"
        assert f"sentinel-{alert.model_id}-{alert.id}" == payload["dedup_key"]
        assert payload["payload"]["summary"] == "Test Alert"
        assert payload["payload"]["source"] == "sentinel"
        assert payload["payload"]["severity"] == "warning"
        assert payload["payload"]["custom_details"]["message"] == "This is a test alert message"
        assert payload["payload"]["custom_details"]["model_id"] == "test-model-123"

    def test_build_payload_critical(self, critical_alert: Alert) -> None:
        """Test building payload for critical alert."""
        channel = PagerDutyChannel(routing_key="test-routing-key-12345")

        payload = channel._build_payload(critical_alert)

        assert payload["payload"]["severity"] == "critical"

    def test_build_payload_info(self, info_alert: Alert) -> None:
        """Test building payload for info alert."""
        channel = PagerDutyChannel(routing_key="test-routing-key-12345")

        payload = channel._build_payload(info_alert)

        assert payload["payload"]["severity"] == "info"

    def test_build_payload_with_component_and_group(self, alert: Alert) -> None:
        """Test building payload with component and group."""
        channel = PagerDutyChannel(
            routing_key="test-routing-key-12345",
            component="ml-models",
            group="production",
        )

        payload = channel._build_payload(alert)

        assert payload["payload"]["component"] == "ml-models"
        assert payload["payload"]["group"] == "production"

    def test_build_payload_with_drift_report(self, alert: Alert) -> None:
        """Test building payload includes drift report id."""
        channel = PagerDutyChannel(routing_key="test-routing-key-12345")

        payload = channel._build_payload(alert)

        assert payload["payload"]["custom_details"]["drift_report_id"] == "report-456"

    def test_build_payload_without_drift_report(self, critical_alert: Alert) -> None:
        """Test building payload without drift report id."""
        channel = PagerDutyChannel(routing_key="test-routing-key-12345")

        payload = channel._build_payload(critical_alert)

        assert "drift_report_id" not in payload["payload"]["custom_details"]

    def test_build_payload_includes_metadata(self, alert: Alert) -> None:
        """Test building payload includes alert metadata."""
        channel = PagerDutyChannel(routing_key="test-routing-key-12345")

        payload = channel._build_payload(alert)

        assert payload["payload"]["custom_details"]["score"] == 0.15

    @pytest.mark.asyncio
    async def test_resolve_success(self, alert: Alert) -> None:
        """Test successful incident resolution."""
        channel = PagerDutyChannel(routing_key="test-routing-key-12345")

        with patch("httpx.AsyncClient") as mock_client_class:
            mock_client = AsyncMock()
            mock_response = MagicMock()
            mock_response.raise_for_status = MagicMock()
            mock_client.post = AsyncMock(return_value=mock_response)
            mock_client.__aenter__ = AsyncMock(return_value=mock_client)
            mock_client.__aexit__ = AsyncMock()
            mock_client_class.return_value = mock_client

            result = await channel.resolve(alert)

            assert result is True
            mock_client.post.assert_called_once()
            call_args = mock_client.post.call_args
            payload = call_args[1]["json"]
            assert payload["event_action"] == "resolve"
            assert payload["dedup_key"] == f"sentinel-{alert.model_id}-{alert.id}"

    @pytest.mark.asyncio
    async def test_resolve_failure(self, alert: Alert) -> None:
        """Test incident resolution failure."""
        channel = PagerDutyChannel(routing_key="test-routing-key-12345")

        with patch("sentinel.alerts.pagerduty.httpx") as mock_httpx:
            mock_client = AsyncMock()
            mock_client.post.side_effect = Exception("Connection failed")
            mock_httpx.AsyncClient.return_value.__aenter__.return_value = mock_client

            result = await channel.resolve(alert)

            assert result is False

    def test_get_config(self) -> None:
        """Test getting channel configuration."""
        channel = PagerDutyChannel(
            routing_key="secret-routing-key-12345",
            source="my-source",
            component="my-component",
            group="my-group",
        )

        config = channel.get_config()

        assert config["name"] == "pagerduty"
        assert config["routing_key"] == "***"  # Should be hidden
        assert config["source"] == "my-source"
        assert config["component"] == "my-component"
        assert config["group"] == "my-group"

    def test_get_config_defaults(self) -> None:
        """Test getting channel configuration with defaults."""
        channel = PagerDutyChannel(routing_key="secret-routing-key-12345")

        config = channel.get_config()

        assert config["name"] == "pagerduty"
        assert config["source"] == "sentinel"
        assert config["component"] is None
        assert config["group"] is None

"""Tests for alert channel base class."""

from abc import ABC
from datetime import datetime
from typing import Any

import pytest

from sentinel.alerts.base import AlertChannel
from sentinel.core.models import Alert
from sentinel.core.types import AlertSeverity


class ConcreteAlertChannel(AlertChannel):
    """Concrete implementation for testing abstract class."""

    name = "test_channel"

    def __init__(self, should_succeed: bool = True) -> None:
        self._should_succeed = should_succeed
        self.sent_alerts: list[Alert] = []
        self.connection_tested = False

    async def send(self, alert: Alert) -> bool:
        """Send an alert through this channel."""
        self.sent_alerts.append(alert)
        return self._should_succeed

    async def test_connection(self) -> bool:
        """Test the channel connection."""
        self.connection_tested = True
        return self._should_succeed


@pytest.fixture
def sample_alert() -> Alert:
    """Create a sample alert for testing."""
    return Alert(
        id="alert-123",
        model_id="model-456",
        timestamp=datetime(2024, 1, 15, 10, 30),
        severity=AlertSeverity.WARNING,
        title="Drift Detected",
        message="Feature 'age' has exceeded the warning threshold with a drift score of 0.15",
    )


@pytest.fixture
def channel() -> ConcreteAlertChannel:
    """Create a concrete alert channel for testing."""
    return ConcreteAlertChannel()


class TestAlertChannelAbstract:
    """Tests for AlertChannel abstract class structure."""

    def test_is_abstract_class(self) -> None:
        """Test that AlertChannel is an abstract base class."""
        assert issubclass(AlertChannel, ABC)

    def test_cannot_instantiate_directly(self) -> None:
        """Test that AlertChannel cannot be instantiated directly."""
        with pytest.raises(TypeError):
            AlertChannel()  # type: ignore

    def test_send_is_abstract(self) -> None:
        """Test that send method is abstract."""
        # Check that send is marked as abstract
        assert hasattr(AlertChannel.send, "__isabstractmethod__")
        assert AlertChannel.send.__isabstractmethod__ is True

    def test_test_connection_is_abstract(self) -> None:
        """Test that test_connection method is abstract."""
        assert hasattr(AlertChannel.test_connection, "__isabstractmethod__")
        assert AlertChannel.test_connection.__isabstractmethod__ is True

    def test_format_message_is_not_abstract(self) -> None:
        """Test that format_message is a concrete method."""
        # format_message should not be abstract (it has a default implementation)
        assert not hasattr(AlertChannel.format_message, "__isabstractmethod__") or \
               not AlertChannel.format_message.__isabstractmethod__

    def test_get_config_is_not_abstract(self) -> None:
        """Test that get_config is a concrete method."""
        assert not hasattr(AlertChannel.get_config, "__isabstractmethod__") or \
               not AlertChannel.get_config.__isabstractmethod__


class TestAlertChannelName:
    """Tests for channel name attribute."""

    def test_default_name(self) -> None:
        """Test that base class has default name."""
        assert AlertChannel.name == "base"

    def test_concrete_name_override(self, channel: ConcreteAlertChannel) -> None:
        """Test that concrete class can override name."""
        assert channel.name == "test_channel"


class TestAlertChannelSend:
    """Tests for send method."""

    @pytest.mark.asyncio
    async def test_send_success(
        self, channel: ConcreteAlertChannel, sample_alert: Alert
    ) -> None:
        """Test successful alert sending."""
        result = await channel.send(sample_alert)

        assert result is True
        assert len(channel.sent_alerts) == 1
        assert channel.sent_alerts[0] == sample_alert

    @pytest.mark.asyncio
    async def test_send_failure(self, sample_alert: Alert) -> None:
        """Test failed alert sending."""
        channel = ConcreteAlertChannel(should_succeed=False)

        result = await channel.send(sample_alert)

        assert result is False

    @pytest.mark.asyncio
    async def test_send_multiple_alerts(
        self, channel: ConcreteAlertChannel
    ) -> None:
        """Test sending multiple alerts."""
        alerts = [
            Alert(
                model_id="model-1",
                severity=AlertSeverity.INFO,
                title="Alert 1",
                message="Message 1",
            ),
            Alert(
                model_id="model-2",
                severity=AlertSeverity.WARNING,
                title="Alert 2",
                message="Message 2",
            ),
            Alert(
                model_id="model-3",
                severity=AlertSeverity.CRITICAL,
                title="Alert 3",
                message="Message 3",
            ),
        ]

        for alert in alerts:
            await channel.send(alert)

        assert len(channel.sent_alerts) == 3


class TestAlertChannelTestConnection:
    """Tests for test_connection method."""

    @pytest.mark.asyncio
    async def test_connection_success(self, channel: ConcreteAlertChannel) -> None:
        """Test successful connection test."""
        result = await channel.test_connection()

        assert result is True
        assert channel.connection_tested is True

    @pytest.mark.asyncio
    async def test_connection_failure(self) -> None:
        """Test failed connection test."""
        channel = ConcreteAlertChannel(should_succeed=False)

        result = await channel.test_connection()

        assert result is False


class TestAlertChannelFormatMessage:
    """Tests for format_message method."""

    def test_format_info_alert(self, channel: ConcreteAlertChannel) -> None:
        """Test formatting an INFO alert."""
        alert = Alert(
            model_id="model-123",
            severity=AlertSeverity.INFO,
            title="Informational Alert",
            message="This is an informational message",
        )

        result = channel.format_message(alert)

        assert "[INFO]" in result
        assert "Informational Alert" in result
        assert "This is an informational message" in result

    def test_format_warning_alert(
        self, channel: ConcreteAlertChannel, sample_alert: Alert
    ) -> None:
        """Test formatting a WARNING alert."""
        result = channel.format_message(sample_alert)

        assert "[WARNING]" in result
        assert sample_alert.title in result
        assert sample_alert.message in result

    def test_format_critical_alert(self, channel: ConcreteAlertChannel) -> None:
        """Test formatting a CRITICAL alert."""
        alert = Alert(
            model_id="model-123",
            severity=AlertSeverity.CRITICAL,
            title="Critical Issue",
            message="Immediate action required",
        )

        result = channel.format_message(alert)

        assert "[CRITICAL]" in result
        assert "Critical Issue" in result
        assert "Immediate action required" in result

    def test_format_message_structure(
        self, channel: ConcreteAlertChannel, sample_alert: Alert
    ) -> None:
        """Test the structure of formatted message."""
        result = channel.format_message(sample_alert)

        # Should have severity in brackets, title, and message
        lines = result.split("\n")
        assert len(lines) >= 2
        assert "[WARNING]" in lines[0]
        assert sample_alert.title in lines[0]

    def test_format_all_severities(self, channel: ConcreteAlertChannel) -> None:
        """Test formatting with all severity levels."""
        for severity in AlertSeverity:
            alert = Alert(
                model_id="model-123",
                severity=severity,
                title="Test Title",
                message="Test message",
            )

            result = channel.format_message(alert)

            # Verify severity appears uppercase in brackets
            assert f"[{severity.value.upper()}]" in result


class TestAlertChannelGetConfig:
    """Tests for get_config method."""

    def test_get_config_returns_dict(self, channel: ConcreteAlertChannel) -> None:
        """Test that get_config returns a dictionary."""
        config = channel.get_config()

        assert isinstance(config, dict)

    def test_get_config_contains_name(self, channel: ConcreteAlertChannel) -> None:
        """Test that get_config contains the channel name."""
        config = channel.get_config()

        assert "name" in config
        assert config["name"] == "test_channel"

    def test_get_config_default_implementation(self) -> None:
        """Test that base implementation returns minimal config."""
        channel = ConcreteAlertChannel()
        config = channel.get_config()

        # Should only have name by default
        assert config == {"name": "test_channel"}


class TestAlertChannelInheritance:
    """Tests for proper inheritance behavior."""

    def test_concrete_class_is_valid(self) -> None:
        """Test that concrete implementation can be instantiated."""
        channel = ConcreteAlertChannel()
        assert isinstance(channel, AlertChannel)

    def test_multiple_inheritance_levels(self) -> None:
        """Test that multi-level inheritance works."""

        class ExtendedChannel(ConcreteAlertChannel):
            """Extended channel with additional functionality."""

            name = "extended_channel"

            async def send(self, alert: Alert) -> bool:
                # Add logging before sending
                result = await super().send(alert)
                return result

        channel = ExtendedChannel()
        assert isinstance(channel, AlertChannel)
        assert isinstance(channel, ConcreteAlertChannel)
        assert channel.name == "extended_channel"

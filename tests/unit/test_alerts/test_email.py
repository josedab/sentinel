"""Tests for Email alert channel."""

from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sentinel.alerts.email import EmailChannel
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
    )


class TestEmailChannel:
    """Tests for EmailChannel class."""

    def test_init(self) -> None:
        """Test channel initialization."""
        channel = EmailChannel(
            smtp_host="smtp.example.com",
            smtp_port=465,
            username="user@example.com",
            password="secret",
            from_email="alerts@example.com",
            to_emails=["admin@example.com", "team@example.com"],
            use_tls=True,
        )

        assert channel.smtp_host == "smtp.example.com"
        assert channel.smtp_port == 465
        assert channel.username == "user@example.com"
        assert channel.password == "secret"
        assert channel.from_email == "alerts@example.com"
        assert channel.to_emails == ["admin@example.com", "team@example.com"]
        assert channel.use_tls is True

    def test_init_defaults(self) -> None:
        """Test channel initialization with defaults."""
        channel = EmailChannel(
            smtp_host="smtp.example.com",
            username="user@example.com",
        )

        assert channel.smtp_port == 587
        assert channel.from_email == "user@example.com"  # Falls back to username
        assert channel.to_emails == []
        assert channel.use_tls is True

    @pytest.mark.asyncio
    async def test_send_no_recipients(self, alert: Alert) -> None:
        """Test sending without recipients."""
        channel = EmailChannel(
            smtp_host="smtp.example.com",
            username="user@example.com",
        )

        with patch.dict("sys.modules", {"aiosmtplib": MagicMock()}):
            result = await channel.send(alert)

            assert result is False

    @pytest.mark.asyncio
    async def test_send_success(self, alert: Alert) -> None:
        """Test successful email sending."""
        channel = EmailChannel(
            smtp_host="smtp.example.com",
            username="user@example.com",
            password="secret",
            to_emails=["admin@example.com"],
        )

        with patch.dict("sys.modules", {"aiosmtplib": MagicMock()}):
            import sys
            mock_aiosmtplib = sys.modules["aiosmtplib"]
            mock_aiosmtplib.send = AsyncMock()

            result = await channel.send(alert)

            assert result is True
            mock_aiosmtplib.send.assert_called_once()

    @pytest.mark.asyncio
    async def test_send_failure(self, alert: Alert) -> None:
        """Test email sending failure."""
        channel = EmailChannel(
            smtp_host="smtp.example.com",
            username="user@example.com",
            password="secret",
            to_emails=["admin@example.com"],
        )

        with patch.dict("sys.modules", {"aiosmtplib": MagicMock()}):
            import sys
            mock_aiosmtplib = sys.modules["aiosmtplib"]
            mock_aiosmtplib.send = AsyncMock(side_effect=Exception("SMTP error"))

            with pytest.raises(AlertChannelError) as exc_info:
                await channel.send(alert)

            assert "email" in str(exc_info.value).lower()

    @pytest.mark.asyncio
    async def test_test_connection_success(self) -> None:
        """Test successful connection test."""
        channel = EmailChannel(
            smtp_host="smtp.example.com",
            username="user@example.com",
            password="secret",
        )

        with patch.dict("sys.modules", {"aiosmtplib": MagicMock()}):
            import sys
            mock_aiosmtplib = sys.modules["aiosmtplib"]

            mock_smtp = AsyncMock()
            mock_smtp.connect = AsyncMock()
            mock_smtp.starttls = AsyncMock()
            mock_smtp.login = AsyncMock()
            mock_smtp.quit = AsyncMock()
            mock_aiosmtplib.SMTP = MagicMock(return_value=mock_smtp)

            result = await channel.test_connection()

            assert result is True
            mock_smtp.connect.assert_called_once()
            mock_smtp.starttls.assert_called_once()
            mock_smtp.login.assert_called_once()
            mock_smtp.quit.assert_called_once()

    @pytest.mark.asyncio
    async def test_test_connection_failure(self) -> None:
        """Test failed connection test."""
        channel = EmailChannel(
            smtp_host="smtp.example.com",
            username="user@example.com",
            password="secret",
        )

        with patch.dict("sys.modules", {"aiosmtplib": MagicMock()}):
            import sys
            mock_aiosmtplib = sys.modules["aiosmtplib"]

            mock_smtp = AsyncMock()
            mock_smtp.connect = AsyncMock(side_effect=Exception("Connection failed"))
            mock_aiosmtplib.SMTP = MagicMock(return_value=mock_smtp)

            result = await channel.test_connection()

            assert result is False

    def test_format_html_warning(self, alert: Alert) -> None:
        """Test HTML formatting for warning alert."""
        channel = EmailChannel(
            smtp_host="smtp.example.com",
            username="user@example.com",
        )

        html = channel._format_html(alert)

        assert "#ffc107" in html  # Warning color
        assert alert.title in html
        assert alert.model_id in html
        assert "WARNING" in html

    def test_format_html_critical(self) -> None:
        """Test HTML formatting for critical alert."""
        alert = Alert(
            model_id="test-model",
            severity=AlertSeverity.CRITICAL,
            title="Critical Alert",
            message="Critical message",
        )
        channel = EmailChannel(
            smtp_host="smtp.example.com",
            username="user@example.com",
        )

        html = channel._format_html(alert)

        assert "#dc3545" in html  # Critical color
        assert "CRITICAL" in html

    def test_get_config(self) -> None:
        """Test getting channel configuration."""
        channel = EmailChannel(
            smtp_host="smtp.example.com",
            smtp_port=465,
            from_email="alerts@example.com",
            to_emails=["admin@example.com"],
            use_tls=True,
        )

        config = channel.get_config()

        assert config["name"] == "email"
        assert config["smtp_host"] == "smtp.example.com"
        assert config["smtp_port"] == 465
        assert config["from_email"] == "alerts@example.com"
        assert config["to_emails"] == ["admin@example.com"]
        assert config["use_tls"] is True

    def test_name_attribute(self) -> None:
        """Test channel name attribute."""
        channel = EmailChannel(smtp_host="smtp.example.com")

        assert channel.name == "email"

    def test_format_message(self, alert: Alert) -> None:
        """Test base format_message method."""
        channel = EmailChannel(smtp_host="smtp.example.com")

        message = channel.format_message(alert)

        assert "[WARNING]" in message
        assert alert.title in message
        assert alert.message in message

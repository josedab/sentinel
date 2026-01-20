"""Email alert channel using SMTP."""

import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any

from sentinel.alerts.base import AlertChannel
from sentinel.core.models import Alert
from sentinel.exceptions import AlertChannelError

logger = logging.getLogger(__name__)


class EmailChannel(AlertChannel):
    """Email alert channel using SMTP.

    Requires the aiosmtplib package for async email sending.
    """

    name: str = "email"

    def __init__(
        self,
        smtp_host: str,
        smtp_port: int = 587,
        username: str | None = None,
        password: str | None = None,
        from_email: str | None = None,
        to_emails: list[str] | None = None,
        use_tls: bool = True,
    ) -> None:
        """Initialize email channel.

        Args:
            smtp_host: SMTP server hostname.
            smtp_port: SMTP server port.
            username: SMTP username.
            password: SMTP password.
            from_email: Sender email address.
            to_emails: Recipient email addresses.
            use_tls: Use TLS encryption.
        """
        self.smtp_host = smtp_host
        self.smtp_port = smtp_port
        self.username = username
        self.password = password
        self.from_email = from_email or username
        self.to_emails = to_emails or []
        self.use_tls = use_tls

    async def send(self, alert: Alert) -> bool:
        """Send alert via email.

        Args:
            alert: Alert to send.

        Returns:
            True if sent successfully.
        """
        try:
            import aiosmtplib
        except ImportError:
            raise AlertChannelError(
                self.name,
                "aiosmtplib package not installed. Install with: pip install aiosmtplib",
            )

        if not self.to_emails:
            logger.warning("No recipients configured for email channel")
            return False

        # Create message
        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"[Sentinel] {alert.severity.value.upper()}: {alert.title}"
        msg["From"] = self.from_email
        msg["To"] = ", ".join(self.to_emails)

        # Plain text version
        text_content = self.format_message(alert)
        msg.attach(MIMEText(text_content, "plain"))

        # HTML version
        html_content = self._format_html(alert)
        msg.attach(MIMEText(html_content, "html"))

        try:
            await aiosmtplib.send(
                msg,
                hostname=self.smtp_host,
                port=self.smtp_port,
                username=self.username,
                password=self.password,
                start_tls=self.use_tls,
            )
            logger.info(f"Email alert sent to {len(self.to_emails)} recipients")
            return True

        except Exception as e:
            logger.error(f"Failed to send email alert: {e}")
            raise AlertChannelError(self.name, str(e)) from e

    async def test_connection(self) -> bool:
        """Test SMTP connection."""
        try:
            import aiosmtplib

            smtp = aiosmtplib.SMTP(
                hostname=self.smtp_host,
                port=self.smtp_port,
            )
            await smtp.connect()
            if self.use_tls:
                await smtp.starttls()
            if self.username and self.password:
                await smtp.login(self.username, self.password)
            await smtp.quit()
            return True

        except Exception as e:
            logger.error(f"SMTP connection test failed: {e}")
            return False

    def _format_html(self, alert: Alert) -> str:
        """Format alert as HTML email."""
        severity_colors = {
            "info": "#17a2b8",
            "warning": "#ffc107",
            "critical": "#dc3545",
        }
        color = severity_colors.get(alert.severity.value, "#6c757d")

        return f"""
        <html>
        <body style="font-family: Arial, sans-serif; padding: 20px;">
            <div style="border-left: 4px solid {color}; padding-left: 15px;">
                <h2 style="color: {color}; margin: 0;">
                    [{alert.severity.value.upper()}] {alert.title}
                </h2>
                <p style="color: #666; margin: 10px 0;">
                    Model: {alert.model_id}<br>
                    Time: {alert.timestamp.isoformat()}
                </p>
                <p style="margin: 15px 0;">{alert.message}</p>
            </div>
            <hr style="border: none; border-top: 1px solid #ddd; margin: 20px 0;">
            <p style="color: #999; font-size: 12px;">
                Sent by Sentinel ML Monitoring
            </p>
        </body>
        </html>
        """

    def get_config(self) -> dict[str, Any]:
        """Get channel configuration."""
        return {
            "name": self.name,
            "smtp_host": self.smtp_host,
            "smtp_port": self.smtp_port,
            "from_email": self.from_email,
            "to_emails": self.to_emails,
            "use_tls": self.use_tls,
        }

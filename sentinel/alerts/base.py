"""Abstract base class for alert channels."""

from abc import ABC, abstractmethod
from typing import Any

from sentinel.core.models import Alert


class AlertChannel(ABC):
    """Abstract base class for alert notification channels."""

    name: str = "base"

    @abstractmethod
    async def send(self, alert: Alert) -> bool:
        """Send an alert through this channel.

        Args:
            alert: Alert to send.

        Returns:
            True if sent successfully, False otherwise.
        """
        pass

    @abstractmethod
    async def test_connection(self) -> bool:
        """Test the channel connection.

        Returns:
            True if connection is working.
        """
        pass

    def format_message(self, alert: Alert) -> str:
        """Format alert for display.

        Args:
            alert: Alert to format.

        Returns:
            Formatted message string.
        """
        return f"[{alert.severity.value.upper()}] {alert.title}\n\n{alert.message}"

    def get_config(self) -> dict[str, Any]:
        """Get channel configuration (for serialization).

        Returns:
            Configuration dictionary.
        """
        return {"name": self.name}

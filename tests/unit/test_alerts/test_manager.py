"""Tests for AlertManager."""

from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

from sentinel.alerts.base import AlertChannel
from sentinel.alerts.manager import AlertManager
from sentinel.core.models import Alert, DriftReport, DriftResult
from sentinel.core.types import AlertSeverity, DriftStatus
from sentinel.storage.memory import MemoryStorage


class MockChannel(AlertChannel):
    """Mock alert channel for testing."""

    name = "mock"

    def __init__(self) -> None:
        self.sent_alerts: list[Alert] = []
        self.should_fail = False

    async def send(self, alert: Alert) -> bool:
        if self.should_fail:
            raise Exception("Mock send failure")
        self.sent_alerts.append(alert)
        return True

    async def test_connection(self) -> bool:
        return not self.should_fail

    def get_config(self) -> dict:
        return {"name": self.name}


@pytest.fixture
def drift_report() -> DriftReport:
    """Create a sample drift report."""
    now = datetime.utcnow()
    return DriftReport(
        model_id="test-model-123",
        reference_start=now - timedelta(days=7),
        reference_end=now - timedelta(days=1),
        current_start=now - timedelta(hours=1),
        current_end=now,
        n_reference=1000,
        n_current=100,
        feature_results=[
            DriftResult(
                feature_name="age",
                detector_type="psi",
                statistic=0.25,
                p_value=0.01,
                drift_score=0.25,
                status=DriftStatus.CRITICAL,
            ),
            DriftResult(
                feature_name="income",
                detector_type="psi",
                statistic=0.15,
                p_value=0.05,
                drift_score=0.15,
                status=DriftStatus.WARNING,
            ),
        ],
        overall_status=DriftStatus.CRITICAL,
        overall_score=0.20,
    )


@pytest.fixture
def no_drift_report() -> DriftReport:
    """Create a drift report with no drift."""
    now = datetime.utcnow()
    return DriftReport(
        model_id="test-model-123",
        reference_start=now - timedelta(days=7),
        reference_end=now - timedelta(days=1),
        current_start=now - timedelta(hours=1),
        current_end=now,
        n_reference=1000,
        n_current=100,
        feature_results=[
            DriftResult(
                feature_name="age",
                detector_type="psi",
                statistic=0.05,
                p_value=0.5,
                drift_score=0.05,
                status=DriftStatus.NO_DRIFT,
            ),
        ],
        overall_status=DriftStatus.NO_DRIFT,
        overall_score=0.05,
    )


class TestAlertManager:
    """Tests for AlertManager class."""

    @pytest_asyncio.fixture
    async def storage(self) -> MemoryStorage:
        """Create memory storage."""
        storage = MemoryStorage()
        await storage.initialize()
        return storage

    @pytest_asyncio.fixture
    async def manager(self, storage: MemoryStorage) -> AlertManager:
        """Create alert manager."""
        return AlertManager(
            storage=storage,
            deduplication_window_minutes=60,
            max_alerts_per_hour=10,
        )

    @pytest.mark.asyncio
    async def test_register_channel(self, manager: AlertManager) -> None:
        """Test registering an alert channel."""
        channel = MockChannel()
        manager.register_channel("test", channel)

        assert "test" in manager._channels
        assert manager._channels["test"] is channel

    @pytest.mark.asyncio
    async def test_unregister_channel(self, manager: AlertManager) -> None:
        """Test unregistering an alert channel."""
        channel = MockChannel()
        manager.register_channel("test", channel)
        manager.unregister_channel("test")

        assert "test" not in manager._channels

    @pytest.mark.asyncio
    async def test_unregister_nonexistent_channel(self, manager: AlertManager) -> None:
        """Test unregistering a channel that doesn't exist."""
        # Should not raise
        manager.unregister_channel("nonexistent")

    @pytest.mark.asyncio
    async def test_set_model_channels(self, manager: AlertManager) -> None:
        """Test setting model-specific channels."""
        manager.set_model_channels("model-1", ["slack", "email"])

        assert manager._model_channels["model-1"] == ["slack", "email"]

    @pytest.mark.asyncio
    async def test_create_alert_from_report(
        self,
        manager: AlertManager,
        drift_report: DriftReport,
    ) -> None:
        """Test creating an alert from a drift report."""
        alert = await manager.create_alert_from_report(drift_report, "Test Model")

        assert alert is not None
        assert alert.model_id == drift_report.model_id
        assert alert.severity == AlertSeverity.CRITICAL
        assert "Test Model" in alert.title
        assert "Drift Detected" in alert.title
        assert drift_report.model_id in alert.message

    @pytest.mark.asyncio
    async def test_create_alert_no_drift(
        self,
        manager: AlertManager,
        no_drift_report: DriftReport,
    ) -> None:
        """Test that no alert is created when there's no drift."""
        alert = await manager.create_alert_from_report(no_drift_report)

        assert alert is None

    @pytest.mark.asyncio
    async def test_alert_deduplication(
        self,
        manager: AlertManager,
        drift_report: DriftReport,
    ) -> None:
        """Test that duplicate alerts are suppressed."""
        # Create first alert
        alert1 = await manager.create_alert_from_report(drift_report)
        assert alert1 is not None

        # Second alert should be deduplicated
        alert2 = await manager.create_alert_from_report(drift_report)
        assert alert2 is None

    @pytest.mark.asyncio
    async def test_send_alert(
        self,
        manager: AlertManager,
        drift_report: DriftReport,
    ) -> None:
        """Test sending an alert through channels."""
        channel = MockChannel()
        manager.register_channel("mock", channel)

        alert = await manager.create_alert_from_report(drift_report)
        assert alert is not None

        results = await manager.send_alert(alert, ["mock"])

        assert results["mock"] is True
        assert len(channel.sent_alerts) == 1
        assert channel.sent_alerts[0].id == alert.id

    @pytest.mark.asyncio
    async def test_send_alert_channel_failure(
        self,
        manager: AlertManager,
        drift_report: DriftReport,
    ) -> None:
        """Test handling of channel send failure."""
        channel = MockChannel()
        channel.should_fail = True
        manager.register_channel("mock", channel)

        alert = await manager.create_alert_from_report(drift_report)
        assert alert is not None

        results = await manager.send_alert(alert, ["mock"])

        assert results["mock"] is False

    @pytest.mark.asyncio
    async def test_send_alert_unknown_channel(
        self,
        manager: AlertManager,
        drift_report: DriftReport,
    ) -> None:
        """Test sending to an unknown channel."""
        alert = await manager.create_alert_from_report(drift_report)
        assert alert is not None

        results = await manager.send_alert(alert, ["nonexistent"])

        assert results["nonexistent"] is False

    @pytest.mark.asyncio
    async def test_send_alert_uses_all_channels(
        self,
        manager: AlertManager,
        drift_report: DriftReport,
    ) -> None:
        """Test that send_alert uses all channels when none specified."""
        channel1 = MockChannel()
        channel2 = MockChannel()
        manager.register_channel("channel1", channel1)
        manager.register_channel("channel2", channel2)

        alert = await manager.create_alert_from_report(drift_report)
        assert alert is not None

        results = await manager.send_alert(alert)

        assert results["channel1"] is True
        assert results["channel2"] is True

    @pytest.mark.asyncio
    async def test_process_drift_report(
        self,
        manager: AlertManager,
        drift_report: DriftReport,
    ) -> None:
        """Test the full process_drift_report flow."""
        channel = MockChannel()
        manager.register_channel("mock", channel)

        alert, results = await manager.process_drift_report(drift_report, "Test Model")

        assert alert is not None
        assert results["mock"] is True
        assert len(channel.sent_alerts) == 1

    @pytest.mark.asyncio
    async def test_process_drift_report_no_drift(
        self,
        manager: AlertManager,
        no_drift_report: DriftReport,
    ) -> None:
        """Test process_drift_report with no drift."""
        alert, results = await manager.process_drift_report(no_drift_report)

        assert alert is None
        assert results == {}

    @pytest.mark.asyncio
    async def test_get_channel_status(self, manager: AlertManager) -> None:
        """Test getting status of all channels."""
        channel = MockChannel()
        manager.register_channel("mock", channel)

        status = manager.get_channel_status()

        assert "mock" in status
        assert status["mock"]["name"] == "mock"

    @pytest.mark.asyncio
    async def test_test_all_channels(self, manager: AlertManager) -> None:
        """Test testing all channels."""
        channel1 = MockChannel()
        channel2 = MockChannel()
        channel2.should_fail = True

        manager.register_channel("passing", channel1)
        manager.register_channel("failing", channel2)

        results = await manager.test_all_channels()

        assert results["passing"] is True
        assert results["failing"] is False

    @pytest.mark.asyncio
    async def test_build_title(
        self,
        manager: AlertManager,
        drift_report: DriftReport,
    ) -> None:
        """Test alert title building."""
        title = manager._build_title(drift_report, "My Model")

        assert "Drift Detected" in title
        assert "My Model" in title
        assert "Critical" in title

    @pytest.mark.asyncio
    async def test_build_title_no_model_name(
        self,
        manager: AlertManager,
        drift_report: DriftReport,
    ) -> None:
        """Test alert title building without model name."""
        title = manager._build_title(drift_report)

        assert drift_report.model_id in title

    @pytest.mark.asyncio
    async def test_build_message(
        self,
        manager: AlertManager,
        drift_report: DriftReport,
    ) -> None:
        """Test alert message building."""
        message = manager._build_message(drift_report)

        assert drift_report.model_id in message
        assert "Overall Score" in message
        assert "Drifted Features" in message
        assert "age" in message  # One of the drifted features

    @pytest.mark.asyncio
    async def test_rate_limiting(
        self,
        manager: AlertManager,
        drift_report: DriftReport,
    ) -> None:
        """Test that rate limiting prevents excessive alerts."""
        # Set low rate limit
        manager.max_alerts_per_hour = 1
        manager.deduplication_window = 0  # Disable deduplication

        # First alert should succeed
        alert1 = await manager.create_alert_from_report(drift_report)
        assert alert1 is not None

        # Second alert should be rate limited
        alert2 = await manager.create_alert_from_report(drift_report)
        assert alert2 is None

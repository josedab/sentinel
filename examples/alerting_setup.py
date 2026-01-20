"""Alert channel configuration example for Sentinel.

This example demonstrates:
- Setting up multiple alert channels (Slack, Email, Webhook)
- Configuring per-model alert routing
- Testing alert channels
- Processing drift reports with alerts
"""

import asyncio
import os

from sentinel.alerts.manager import AlertManager
from sentinel.alerts.slack import SlackChannel
from sentinel.alerts.email import EmailChannel
from sentinel.alerts.webhook import WebhookChannel
from sentinel.storage.memory import MemoryStorage
from sentinel.core.models import DriftReport, DriftResult
from sentinel.core.types import DriftStatus
from datetime import datetime, timedelta
from uuid import uuid4


async def setup_alert_channels() -> AlertManager:
    """Set up alert manager with multiple channels.

    Returns:
        Configured AlertManager instance.
    """
    # Create storage (use MemoryStorage for demo)
    storage = MemoryStorage()

    # Create alert manager with custom settings
    manager = AlertManager(
        storage=storage,
        deduplication_window_minutes=30,  # Deduplicate alerts within 30 minutes
        max_alerts_per_hour=50,  # Rate limit to 50 alerts per hour per model
    )

    print("Setting up alert channels...")

    # Setup Slack channel (using webhook)
    # In production, get this from environment or secrets
    slack_webhook_url = os.environ.get(
        "SLACK_WEBHOOK_URL",
        "https://hooks.slack.com/services/YOUR/WEBHOOK/URL"
    )
    slack_channel = SlackChannel(
        webhook_url=slack_webhook_url,
        channel="#ml-alerts",  # Override channel if needed
        username="Sentinel Bot",
        icon_emoji=":robot_face:",
    )
    manager.register_channel("slack", slack_channel)
    print("  Registered Slack channel")

    # Setup Email channel
    email_channel = EmailChannel(
        smtp_host=os.environ.get("SMTP_HOST", "smtp.gmail.com"),
        smtp_port=int(os.environ.get("SMTP_PORT", "587")),
        username=os.environ.get("SMTP_USERNAME", "sentinel@example.com"),
        password=os.environ.get("SMTP_PASSWORD", "your-app-password"),
        from_address=os.environ.get("ALERT_FROM", "sentinel@example.com"),
        to_addresses=[
            "ml-team@example.com",
            "on-call@example.com",
        ],
        use_tls=True,
    )
    manager.register_channel("email", email_channel)
    print("  Registered Email channel")

    # Setup Webhook channel for custom integrations
    webhook_channel = WebhookChannel(
        url=os.environ.get(
            "ALERT_WEBHOOK_URL",
            "https://api.example.com/alerts/ingest"
        ),
        headers={
            "Authorization": f"Bearer {os.environ.get('WEBHOOK_TOKEN', 'demo-token')}",
            "Content-Type": "application/json",
        },
        timeout=10.0,
    )
    manager.register_channel("webhook", webhook_channel)
    print("  Registered Webhook channel")

    return manager


def setup_model_routing(manager: AlertManager) -> None:
    """Configure per-model alert routing.

    Different models can have different alert channel configurations.
    """
    print("\nConfiguring per-model alert routing...")

    # Critical production model - notify all channels
    manager.set_model_channels(
        model_id="prod-fraud-detector",
        channel_names=["slack", "email", "webhook"],
    )
    print("  prod-fraud-detector -> slack, email, webhook")

    # Internal model - Slack only
    manager.set_model_channels(
        model_id="internal-recommender",
        channel_names=["slack"],
    )
    print("  internal-recommender -> slack")

    # Experimental model - webhook only (for logging)
    manager.set_model_channels(
        model_id="experimental-model",
        channel_names=["webhook"],
    )
    print("  experimental-model -> webhook")


async def test_channels(manager: AlertManager) -> None:
    """Test all registered alert channels.

    This verifies connectivity before going to production.
    """
    print("\nTesting alert channels...")

    results = await manager.test_all_channels()

    for channel_name, success in results.items():
        status = "OK" if success else "FAILED"
        print(f"  {channel_name}: {status}")

    if not all(results.values()):
        print("\n  Warning: Some channels failed connectivity test!")
        print("  Check your configuration and credentials.")


def create_sample_drift_report(
    model_id: str,
    status: DriftStatus,
    score: float,
) -> DriftReport:
    """Create a sample drift report for testing.

    Args:
        model_id: Model identifier.
        status: Overall drift status.
        score: Overall drift score.

    Returns:
        Sample DriftReport.
    """
    now = datetime.now()

    return DriftReport(
        id=str(uuid4()),
        model_id=model_id,
        overall_status=status,
        overall_score=score,
        feature_results={
            "feature_a": DriftResult(
                feature_name="feature_a",
                status=status,
                score=score,
                statistic=score * 0.8,
                method="ks_test",
            ),
            "feature_b": DriftResult(
                feature_name="feature_b",
                status=DriftStatus.NO_DRIFT,
                score=0.05,
                statistic=0.04,
                method="ks_test",
            ),
        },
        drifted_features=["feature_a"] if status != DriftStatus.NO_DRIFT else [],
        critical_features=["feature_a"] if status == DriftStatus.CRITICAL else [],
        n_reference=1000,
        n_current=500,
        reference_start=now - timedelta(days=30),
        reference_end=now - timedelta(days=1),
        current_start=now - timedelta(hours=1),
        current_end=now,
        timestamp=now,
    )


async def demo_alert_processing(manager: AlertManager) -> None:
    """Demonstrate alert processing workflow.

    Shows how drift reports trigger alerts through configured channels.
    """
    print("\n=== Demonstrating Alert Processing ===\n")

    # Scenario 1: No drift - no alert should be created
    print("Scenario 1: No drift detected")
    report = create_sample_drift_report(
        model_id="prod-fraud-detector",
        status=DriftStatus.NO_DRIFT,
        score=0.05,
    )
    alert, results = await manager.process_drift_report(
        report,
        model_name="Fraud Detection Model",
    )
    if alert is None:
        print("  No alert created (as expected for no drift)")

    # Scenario 2: Warning level drift
    print("\nScenario 2: Warning level drift")
    report = create_sample_drift_report(
        model_id="prod-fraud-detector",
        status=DriftStatus.WARNING,
        score=0.15,
    )
    alert, results = await manager.process_drift_report(
        report,
        model_name="Fraud Detection Model",
    )
    if alert:
        print(f"  Created alert: {alert.id}")
        print(f"  Severity: {alert.severity}")
        print(f"  Sent to channels: {list(results.keys())}")
        for channel, success in results.items():
            status = "delivered" if success else "failed"
            print(f"    {channel}: {status}")

    # Scenario 3: Critical drift (deduplication test)
    print("\nScenario 3: Critical drift (testing deduplication)")
    report = create_sample_drift_report(
        model_id="prod-fraud-detector",
        status=DriftStatus.CRITICAL,
        score=0.35,
    )
    alert, results = await manager.process_drift_report(
        report,
        model_name="Fraud Detection Model",
    )
    if alert is None:
        print("  Alert deduplicated (existing alert within window)")
    else:
        print(f"  Created alert: {alert.id}")

    # Scenario 4: Different model (no deduplication)
    print("\nScenario 4: Different model alert")
    report = create_sample_drift_report(
        model_id="internal-recommender",
        status=DriftStatus.WARNING,
        score=0.12,
    )
    alert, results = await manager.process_drift_report(
        report,
        model_name="Product Recommender",
    )
    if alert:
        print(f"  Created alert: {alert.id}")
        print(f"  Sent to: {list(results.keys())}")  # Should only be slack


def show_channel_status(manager: AlertManager) -> None:
    """Display current status of all channels."""
    print("\n=== Channel Status ===\n")

    status = manager.get_channel_status()
    for name, config in status.items():
        print(f"{name}:")
        for key, value in config.items():
            print(f"  {key}: {value}")


async def main() -> None:
    """Run alerting setup example."""
    print("=== Sentinel Alerting Setup Example ===\n")

    # Setup alert channels
    manager = await setup_alert_channels()

    # Configure per-model routing
    setup_model_routing(manager)

    # Test channels (in real setup, do this before production)
    # Commented out since demo URLs won't work
    # await test_channels(manager)

    # Show channel configuration
    show_channel_status(manager)

    # Demonstrate alert processing
    await demo_alert_processing(manager)

    print("\n=== Alerting setup example completed ===")
    print("\nNote: In production, configure real webhook URLs and SMTP settings")
    print("via environment variables:")
    print("  - SLACK_WEBHOOK_URL")
    print("  - SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD")
    print("  - ALERT_WEBHOOK_URL, WEBHOOK_TOKEN")


if __name__ == "__main__":
    asyncio.run(main())

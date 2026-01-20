"""Alerting system for Sentinel."""

from sentinel.alerts.base import AlertChannel
from sentinel.alerts.email import EmailChannel
from sentinel.alerts.manager import AlertManager
from sentinel.alerts.pagerduty import PagerDutyChannel
from sentinel.alerts.slack import SlackChannel
from sentinel.alerts.webhook import WebhookChannel

__all__ = [
    "AlertChannel",
    "AlertManager",
    "EmailChannel",
    "PagerDutyChannel",
    "SlackChannel",
    "WebhookChannel",
]

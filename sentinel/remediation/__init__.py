"""Automated remediation system for Sentinel.

This module provides automated response capabilities:
- Rule-based remediation triggers
- Action handlers for various remediation strategies
- Approval workflows
- Audit logging
- Runbook automation

Features:
- Automatic model retraining triggers
- Reference data updates
- Model rollback
- Traffic shifting
- Alert escalation
"""

from sentinel.remediation.engine import (
    RemediationEngine,
    RemediationRule,
    RemediationAction,
    RemediationResult,
)
from sentinel.remediation.actions import (
    ActionHandler,
    UpdateReferenceAction,
    RollbackModelAction,
    ScaleDeploymentAction,
    NotifyAction,
    WebhookAction,
    RunbookAction,
)
from sentinel.remediation.triggers import (
    Trigger,
    DriftTrigger,
    AlertTrigger,
    MetricTrigger,
    CompositeTrigger,
)

__all__ = [
    # Engine
    "RemediationEngine",
    "RemediationRule",
    "RemediationAction",
    "RemediationResult",
    # Actions
    "ActionHandler",
    "UpdateReferenceAction",
    "RollbackModelAction",
    "ScaleDeploymentAction",
    "NotifyAction",
    "WebhookAction",
    "RunbookAction",
    # Triggers
    "Trigger",
    "DriftTrigger",
    "AlertTrigger",
    "MetricTrigger",
    "CompositeTrigger",
]

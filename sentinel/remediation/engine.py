"""Remediation engine for automated responses.

This module contains the core engine that evaluates triggers
and executes remediation actions in response to drift, alerts,
or metric conditions.

Trigger Types:
    - drift: Triggers on drift score exceeding threshold
    - alert: Triggers on alert count/severity
    - metric: Triggers on custom metric conditions

Key Features:
    - Approval workflows for critical actions
    - Cooldown periods to prevent action storms
    - Rate limiting per rule
    - Dry-run mode for testing
    - Notifications on trigger, success, and failure

Quick Start:
    Create and run the remediation engine::

        from sentinel.remediation.engine import (
            RemediationEngine,
            RemediationRule,
            RemediationAction,
        )
        from sentinel.remediation.actions import create_action_registry

        # Create action registry
        registry = create_action_registry(
            sentinel_client=sentinel,
            alert_manager=alerts,
        )

        # Create engine
        engine = RemediationEngine(
            storage=storage,
            action_registry=registry,
            notification_handler=send_notification,
        )

        # Register a rule
        rule = RemediationRule(
            rule_id="auto-update-on-drift",
            name="Auto Update Reference on Critical Drift",
            trigger_type="drift",
            trigger_config={"threshold": 0.3, "status": "critical"},
            model_selector={"matchLabels": {"env": "production"}},
            actions=[
                RemediationAction(
                    action_type="notify",
                    name="Alert team",
                    config={"channels": ["slack-ml-alerts"]},
                ),
                RemediationAction(
                    action_type="update_reference",
                    name="Update reference data",
                    config={"window_size": 10000},
                ),
            ],
            cooldown_seconds=1800,  # 30 minutes
            max_executions_per_hour=2,
        )
        await engine.register_rule(rule)

        # Start the engine
        await engine.start(evaluation_interval=60)

    Manual trigger with context::

        result = await engine.trigger_rule(
            rule_id="manual-remediation",
            context={"model_id": "fraud-detector", "reason": "manual"},
            force=True,  # Bypass cooldown
        )

    Approval workflow::

        # Rule with approval requirement
        rule = RemediationRule(
            rule_id="critical-rollback",
            require_approval=True,
            auto_approve_after_seconds=3600,  # Auto-approve after 1 hour
            approvers=["ml-team-lead@company.com"],
            ...
        )

        # Approve pending execution
        result = await engine.approve_execution(
            execution_id="exec-123",
            approver="admin@company.com",
        )
"""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable
from uuid import uuid4

logger = logging.getLogger(__name__)


class RemediationStatus(str, Enum):
    """Status of a remediation execution."""

    PENDING = "pending"
    APPROVED = "approved"
    EXECUTING = "executing"
    SUCCESS = "success"
    FAILED = "failed"
    CANCELLED = "cancelled"
    SKIPPED = "skipped"


class ApprovalStatus(str, Enum):
    """Status of remediation approval."""

    NOT_REQUIRED = "not_required"
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    AUTO_APPROVED = "auto_approved"


@dataclass
class RemediationAction:
    """Definition of a remediation action."""

    action_type: str
    name: str
    config: dict[str, Any] = field(default_factory=dict)
    description: str = ""
    timeout_seconds: int = 300
    retries: int = 3
    retry_delay_seconds: int = 30


@dataclass
class RemediationResult:
    """Result of a remediation execution."""

    execution_id: str
    rule_id: str
    status: RemediationStatus
    started_at: datetime
    completed_at: datetime | None = None
    action_results: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "execution_id": self.execution_id,
            "rule_id": self.rule_id,
            "status": self.status.value,
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "action_results": self.action_results,
            "error": self.error,
            "metadata": self.metadata,
        }


@dataclass
class RemediationRule:
    """A remediation rule definition."""

    rule_id: str
    name: str
    description: str = ""

    # Trigger configuration
    trigger_type: str = "drift"
    trigger_config: dict[str, Any] = field(default_factory=dict)

    # Target selection
    model_selector: dict[str, Any] = field(default_factory=dict)

    # Actions to execute
    actions: list[RemediationAction] = field(default_factory=list)

    # Approval settings
    require_approval: bool = False
    auto_approve_after_seconds: int | None = None
    approvers: list[str] = field(default_factory=list)

    # Execution settings
    enabled: bool = True
    dry_run: bool = False
    cooldown_seconds: int = 900  # 15 minutes
    max_executions_per_hour: int = 4

    # Notification settings
    notify_on_trigger: list[str] = field(default_factory=list)
    notify_on_success: list[str] = field(default_factory=list)
    notify_on_failure: list[str] = field(default_factory=list)

    # Metadata
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    tags: dict[str, str] = field(default_factory=dict)


class RemediationEngine:
    """Engine for evaluating and executing remediation rules.

    The engine monitors for trigger conditions and executes
    configured actions when conditions are met.

    Example:
        ```python
        engine = RemediationEngine(storage, action_registry)

        # Register a rule
        rule = RemediationRule(
            rule_id="auto-update-reference",
            name="Auto Update Reference on Drift",
            trigger_type="drift",
            trigger_config={"threshold": 0.3, "status": "critical"},
            actions=[
                RemediationAction(
                    action_type="update_reference",
                    name="Update to recent predictions",
                    config={"window_size": 10000},
                )
            ],
        )
        await engine.register_rule(rule)

        # Start engine
        await engine.start()
        ```
    """

    def __init__(
        self,
        storage: Any,
        action_registry: dict[str, Any] | None = None,
        notification_handler: Callable[[str, dict[str, Any]], Any] | None = None,
    ) -> None:
        """Initialize remediation engine.

        Args:
            storage: Storage backend for state persistence.
            action_registry: Registry of action handlers.
            notification_handler: Handler for sending notifications.
        """
        self.storage = storage
        self.action_registry = action_registry or {}
        self.notification_handler = notification_handler

        self._rules: dict[str, RemediationRule] = {}
        self._executions: dict[str, RemediationResult] = {}
        self._pending_approvals: dict[str, dict[str, Any]] = {}
        self._last_execution: dict[str, datetime] = {}
        self._execution_counts: dict[str, list[datetime]] = {}

        self._running = False
        self._evaluation_task: asyncio.Task[Any] | None = None

    async def start(self, evaluation_interval: int = 60) -> None:
        """Start the remediation engine.

        Args:
            evaluation_interval: Seconds between trigger evaluations.
        """
        self._running = True
        self._evaluation_task = asyncio.create_task(
            self._evaluation_loop(evaluation_interval)
        )
        logger.info("Remediation engine started")

    async def stop(self) -> None:
        """Stop the remediation engine."""
        self._running = False
        if self._evaluation_task:
            self._evaluation_task.cancel()
            try:
                await self._evaluation_task
            except asyncio.CancelledError:
                pass
        logger.info("Remediation engine stopped")

    async def register_rule(self, rule: RemediationRule) -> None:
        """Register a remediation rule.

        Args:
            rule: Rule to register.
        """
        self._rules[rule.rule_id] = rule
        await self._persist_rule(rule)
        logger.info(f"Registered remediation rule: {rule.rule_id}")

    async def unregister_rule(self, rule_id: str) -> None:
        """Unregister a remediation rule.

        Args:
            rule_id: ID of rule to unregister.
        """
        if rule_id in self._rules:
            del self._rules[rule_id]
            await self._delete_rule(rule_id)
            logger.info(f"Unregistered remediation rule: {rule_id}")

    async def trigger_rule(
        self,
        rule_id: str,
        context: dict[str, Any] | None = None,
        force: bool = False,
    ) -> RemediationResult | None:
        """Manually trigger a remediation rule.

        Args:
            rule_id: ID of rule to trigger.
            context: Additional context for execution.
            force: Bypass cooldown and rate limits.

        Returns:
            Execution result or None if skipped.
        """
        rule = self._rules.get(rule_id)
        if not rule:
            raise ValueError(f"Unknown rule: {rule_id}")

        if not rule.enabled and not force:
            logger.info(f"Rule {rule_id} is disabled")
            return None

        # Check cooldown
        if not force and not self._check_cooldown(rule):
            logger.info(f"Rule {rule_id} is in cooldown")
            return None

        # Check rate limit
        if not force and not self._check_rate_limit(rule):
            logger.info(f"Rule {rule_id} rate limited")
            return None

        return await self._execute_rule(rule, context or {})

    async def approve_execution(
        self,
        execution_id: str,
        approver: str,
    ) -> RemediationResult:
        """Approve a pending remediation execution.

        Args:
            execution_id: ID of execution to approve.
            approver: Identity of approver.

        Returns:
            Updated execution result.
        """
        if execution_id not in self._pending_approvals:
            raise ValueError(f"No pending approval for: {execution_id}")

        approval = self._pending_approvals.pop(execution_id)
        rule = self._rules.get(approval["rule_id"])

        if not rule:
            raise ValueError(f"Rule not found: {approval['rule_id']}")

        # Log approval
        logger.info(f"Execution {execution_id} approved by {approver}")

        # Execute actions
        return await self._execute_actions(
            rule,
            approval["context"],
            approval["result"],
        )

    async def reject_execution(
        self,
        execution_id: str,
        rejector: str,
        reason: str = "",
    ) -> RemediationResult:
        """Reject a pending remediation execution.

        Args:
            execution_id: ID of execution to reject.
            rejector: Identity of rejector.
            reason: Rejection reason.

        Returns:
            Updated execution result.
        """
        if execution_id not in self._pending_approvals:
            raise ValueError(f"No pending approval for: {execution_id}")

        approval = self._pending_approvals.pop(execution_id)
        result = approval["result"]

        result.status = RemediationStatus.CANCELLED
        result.completed_at = datetime.utcnow()
        result.error = f"Rejected by {rejector}: {reason}"

        self._executions[execution_id] = result
        logger.info(f"Execution {execution_id} rejected by {rejector}")

        return result

    async def _evaluation_loop(self, interval: int) -> None:
        """Main evaluation loop."""
        while self._running:
            try:
                await self._evaluate_all_rules()
            except Exception as e:
                logger.error(f"Error in evaluation loop: {e}")

            await asyncio.sleep(interval)

    async def _evaluate_all_rules(self) -> None:
        """Evaluate all registered rules."""
        for rule_id, rule in self._rules.items():
            if not rule.enabled:
                continue

            try:
                triggered = await self._evaluate_trigger(rule)
                if triggered:
                    await self.trigger_rule(rule_id, triggered.get("context", {}))
            except Exception as e:
                logger.error(f"Error evaluating rule {rule_id}: {e}")

    async def _evaluate_trigger(self, rule: RemediationRule) -> dict[str, Any] | None:
        """Evaluate if rule's trigger condition is met.

        Args:
            rule: Rule to evaluate.

        Returns:
            Trigger context if triggered, None otherwise.
        """
        trigger_type = rule.trigger_type
        config = rule.trigger_config

        if trigger_type == "drift":
            return await self._evaluate_drift_trigger(rule, config)
        elif trigger_type == "alert":
            return await self._evaluate_alert_trigger(rule, config)
        elif trigger_type == "metric":
            return await self._evaluate_metric_trigger(rule, config)
        else:
            logger.warning(f"Unknown trigger type: {trigger_type}")
            return None

    async def _evaluate_drift_trigger(
        self,
        rule: RemediationRule,
        config: dict[str, Any],
    ) -> dict[str, Any] | None:
        """Evaluate drift-based trigger."""
        threshold = config.get("threshold", 0.2)
        status_filter = config.get("status")  # warning, critical, etc.

        # Get matching models
        models = await self._get_matching_models(rule.model_selector)

        for model_id in models:
            report = await self.storage.get_latest_drift_report(model_id)
            if not report:
                continue

            # Check status filter
            if status_filter and report.overall_status != status_filter:
                continue

            # Check threshold
            if report.overall_score >= threshold:
                return {
                    "triggered": True,
                    "context": {
                        "model_id": model_id,
                        "drift_score": report.overall_score,
                        "drift_status": report.overall_status,
                        "report_id": report.report_id,
                    },
                }

        return None

    async def _evaluate_alert_trigger(
        self,
        rule: RemediationRule,
        config: dict[str, Any],
    ) -> dict[str, Any] | None:
        """Evaluate alert-based trigger."""
        severity = config.get("severity", "critical")
        min_count = config.get("min_count", 1)
        window_minutes = config.get("window_minutes", 60)

        models = await self._get_matching_models(rule.model_selector)

        for model_id in models:
            alerts = await self.storage.get_active_alerts(model_id)

            # Filter by severity and time window
            cutoff = datetime.utcnow() - timedelta(minutes=window_minutes)
            matching = [
                a for a in alerts
                if a.severity == severity and a.timestamp >= cutoff
            ]

            if len(matching) >= min_count:
                return {
                    "triggered": True,
                    "context": {
                        "model_id": model_id,
                        "alert_count": len(matching),
                        "alerts": [a.alert_id for a in matching[:5]],
                    },
                }

        return None

    async def _evaluate_metric_trigger(
        self,
        rule: RemediationRule,
        config: dict[str, Any],
    ) -> dict[str, Any] | None:
        """Evaluate metric-based trigger."""
        metric_name = config.get("metric")
        operator = config.get("operator", "gt")
        threshold = config.get("threshold")

        models = await self._get_matching_models(rule.model_selector)

        for model_id in models:
            metrics = await self.storage.get_model_metrics(model_id)
            value = metrics.get(metric_name)

            if value is None:
                continue

            triggered = self._compare(value, operator, threshold)
            if triggered:
                return {
                    "triggered": True,
                    "context": {
                        "model_id": model_id,
                        "metric": metric_name,
                        "value": value,
                        "threshold": threshold,
                    },
                }

        return None

    async def _get_matching_models(
        self,
        selector: dict[str, Any],
    ) -> list[str]:
        """Get models matching selector."""
        if not selector:
            models = await self.storage.list_models()
            return [m.model_id for m in models]

        # Filter by labels/tags
        labels = selector.get("matchLabels", {})
        models = await self.storage.list_models()

        return [
            m.model_id for m in models
            if all(
                m.metadata.get("labels", {}).get(k) == v
                for k, v in labels.items()
            )
        ]

    def _compare(self, value: float, operator: str, threshold: float) -> bool:
        """Compare value against threshold."""
        ops = {
            "gt": lambda v, t: v > t,
            "gte": lambda v, t: v >= t,
            "lt": lambda v, t: v < t,
            "lte": lambda v, t: v <= t,
            "eq": lambda v, t: v == t,
            "ne": lambda v, t: v != t,
        }
        return ops.get(operator, lambda v, t: False)(value, threshold)

    def _check_cooldown(self, rule: RemediationRule) -> bool:
        """Check if rule is past cooldown period."""
        last = self._last_execution.get(rule.rule_id)
        if not last:
            return True

        elapsed = (datetime.utcnow() - last).total_seconds()
        return elapsed >= rule.cooldown_seconds

    def _check_rate_limit(self, rule: RemediationRule) -> bool:
        """Check if rule is within rate limit."""
        executions = self._execution_counts.get(rule.rule_id, [])

        # Remove old executions
        cutoff = datetime.utcnow() - timedelta(hours=1)
        executions = [e for e in executions if e >= cutoff]
        self._execution_counts[rule.rule_id] = executions

        return len(executions) < rule.max_executions_per_hour

    async def _execute_rule(
        self,
        rule: RemediationRule,
        context: dict[str, Any],
    ) -> RemediationResult:
        """Execute a remediation rule.

        Args:
            rule: Rule to execute.
            context: Execution context.

        Returns:
            Execution result.
        """
        execution_id = str(uuid4())
        result = RemediationResult(
            execution_id=execution_id,
            rule_id=rule.rule_id,
            status=RemediationStatus.PENDING,
            started_at=datetime.utcnow(),
            metadata={"context": context},
        )

        # Send trigger notification
        if rule.notify_on_trigger:
            await self._notify(
                rule.notify_on_trigger,
                {
                    "type": "trigger",
                    "rule_id": rule.rule_id,
                    "rule_name": rule.name,
                    "context": context,
                },
            )

        # Check if approval required
        if rule.require_approval:
            result.status = RemediationStatus.PENDING
            self._pending_approvals[execution_id] = {
                "rule_id": rule.rule_id,
                "context": context,
                "result": result,
                "requested_at": datetime.utcnow(),
            }

            # Schedule auto-approval if configured
            if rule.auto_approve_after_seconds:
                asyncio.create_task(
                    self._auto_approve(execution_id, rule.auto_approve_after_seconds)
                )

            logger.info(f"Execution {execution_id} pending approval")
            return result

        # Execute immediately
        return await self._execute_actions(rule, context, result)

    async def _auto_approve(self, execution_id: str, delay: int) -> None:
        """Auto-approve execution after delay."""
        await asyncio.sleep(delay)

        if execution_id in self._pending_approvals:
            logger.info(f"Auto-approving execution {execution_id}")
            await self.approve_execution(execution_id, "auto-approval")

    async def _execute_actions(
        self,
        rule: RemediationRule,
        context: dict[str, Any],
        result: RemediationResult,
    ) -> RemediationResult:
        """Execute rule actions.

        Args:
            rule: Rule being executed.
            context: Execution context.
            result: Execution result to update.

        Returns:
            Updated execution result.
        """
        result.status = RemediationStatus.EXECUTING

        # Record execution
        self._last_execution[rule.rule_id] = datetime.utcnow()
        self._execution_counts.setdefault(rule.rule_id, []).append(datetime.utcnow())

        all_success = True
        for action in rule.actions:
            try:
                action_result = await self._execute_action(
                    action,
                    context,
                    dry_run=rule.dry_run,
                )
                result.action_results.append(action_result)

                if not action_result.get("success", False):
                    all_success = False
                    if not action.config.get("continue_on_failure", False):
                        break

            except Exception as e:
                logger.error(f"Action {action.name} failed: {e}")
                result.action_results.append({
                    "action": action.name,
                    "success": False,
                    "error": str(e),
                })
                all_success = False
                break

        result.status = RemediationStatus.SUCCESS if all_success else RemediationStatus.FAILED
        result.completed_at = datetime.utcnow()

        self._executions[result.execution_id] = result

        # Send completion notification
        notify_list = rule.notify_on_success if all_success else rule.notify_on_failure
        if notify_list:
            await self._notify(
                notify_list,
                {
                    "type": "completion",
                    "rule_id": rule.rule_id,
                    "rule_name": rule.name,
                    "status": result.status.value,
                    "results": result.action_results,
                },
            )

        return result

    async def _execute_action(
        self,
        action: RemediationAction,
        context: dict[str, Any],
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Execute a single action.

        Args:
            action: Action to execute.
            context: Execution context.
            dry_run: If True, log but don't execute.

        Returns:
            Action result dictionary.
        """
        handler = self.action_registry.get(action.action_type)
        if not handler:
            raise ValueError(f"Unknown action type: {action.action_type}")

        if dry_run:
            logger.info(f"[DRY RUN] Would execute action: {action.name}")
            return {
                "action": action.name,
                "success": True,
                "dry_run": True,
            }

        # Execute with retry
        last_error = None
        for attempt in range(action.retries + 1):
            try:
                result = await asyncio.wait_for(
                    handler.execute(action.config, context),
                    timeout=action.timeout_seconds,
                )
                return {
                    "action": action.name,
                    "success": True,
                    "result": result,
                    "attempts": attempt + 1,
                }
            except asyncio.TimeoutError:
                last_error = "Timeout"
                logger.warning(f"Action {action.name} timed out (attempt {attempt + 1})")
            except Exception as e:
                last_error = str(e)
                logger.warning(f"Action {action.name} failed (attempt {attempt + 1}): {e}")

            if attempt < action.retries:
                await asyncio.sleep(action.retry_delay_seconds)

        return {
            "action": action.name,
            "success": False,
            "error": last_error,
            "attempts": action.retries + 1,
        }

    async def _notify(
        self,
        channels: list[str],
        payload: dict[str, Any],
    ) -> None:
        """Send notification to channels."""
        if self.notification_handler:
            for channel in channels:
                try:
                    await self.notification_handler(channel, payload)
                except Exception as e:
                    logger.error(f"Failed to notify {channel}: {e}")

    async def _persist_rule(self, rule: RemediationRule) -> None:
        """Persist rule to storage."""
        # Implementation depends on storage backend
        pass

    async def _delete_rule(self, rule_id: str) -> None:
        """Delete rule from storage."""
        # Implementation depends on storage backend
        pass

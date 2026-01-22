"""Trigger definitions for remediation rules.

This module provides trigger classes that define conditions
for automated remediation actions.
"""

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)


class TriggerOperator(str, Enum):
    """Comparison operators for triggers."""

    GT = "gt"
    GTE = "gte"
    LT = "lt"
    LTE = "lte"
    EQ = "eq"
    NE = "ne"
    IN = "in"
    NOT_IN = "not_in"
    CONTAINS = "contains"
    MATCHES = "matches"


class LogicalOperator(str, Enum):
    """Logical operators for combining triggers."""

    AND = "and"
    OR = "or"
    NOT = "not"


@dataclass
class TriggerResult:
    """Result of trigger evaluation."""

    triggered: bool
    reason: str = ""
    context: dict[str, Any] = field(default_factory=dict)
    evaluated_at: datetime = field(default_factory=datetime.utcnow)


class Trigger(ABC):
    """Abstract base class for triggers."""

    @abstractmethod
    async def evaluate(
        self,
        storage: Any,
        model_id: str | None = None,
    ) -> TriggerResult:
        """Evaluate trigger condition.

        Args:
            storage: Storage backend for data access.
            model_id: Optional model to evaluate against.

        Returns:
            Trigger evaluation result.
        """
        pass

    def _compare(
        self,
        value: Any,
        operator: TriggerOperator,
        target: Any,
    ) -> bool:
        """Compare value against target using operator."""
        if operator == TriggerOperator.GT:
            return value > target
        elif operator == TriggerOperator.GTE:
            return value >= target
        elif operator == TriggerOperator.LT:
            return value < target
        elif operator == TriggerOperator.LTE:
            return value <= target
        elif operator == TriggerOperator.EQ:
            return value == target
        elif operator == TriggerOperator.NE:
            return value != target
        elif operator == TriggerOperator.IN:
            return value in target
        elif operator == TriggerOperator.NOT_IN:
            return value not in target
        elif operator == TriggerOperator.CONTAINS:
            return target in value
        elif operator == TriggerOperator.MATCHES:
            import re
            return bool(re.match(target, str(value)))
        return False


@dataclass
class DriftTrigger(Trigger):
    """Trigger based on drift detection results.

    Fires when drift score or status meets specified conditions.

    Example:
        ```python
        trigger = DriftTrigger(
            score_threshold=0.3,
            score_operator=TriggerOperator.GTE,
            status=["warning", "critical"],
            sustained_minutes=5,
        )
        ```
    """

    # Score-based conditions
    score_threshold: float | None = None
    score_operator: TriggerOperator = TriggerOperator.GTE

    # Status-based conditions
    status: list[str] | None = None  # e.g., ["warning", "critical"]

    # Feature-specific conditions
    feature_name: str | None = None
    feature_threshold: float | None = None

    # Time-based conditions
    sustained_minutes: int = 0  # Must be triggered for this duration
    within_minutes: int = 60  # Look back window

    async def evaluate(
        self,
        storage: Any,
        model_id: str | None = None,
    ) -> TriggerResult:
        """Evaluate drift trigger."""
        if not model_id:
            return TriggerResult(triggered=False, reason="No model specified")

        # Get latest drift report
        report = await storage.get_latest_drift_report(model_id)
        if not report:
            return TriggerResult(triggered=False, reason="No drift report available")

        # Check if report is within time window
        cutoff = datetime.utcnow() - timedelta(minutes=self.within_minutes)
        if report.timestamp < cutoff:
            return TriggerResult(
                triggered=False,
                reason=f"Latest report older than {self.within_minutes} minutes",
            )

        # Check status condition
        if self.status:
            if report.overall_status not in self.status:
                return TriggerResult(
                    triggered=False,
                    reason=f"Status {report.overall_status} not in {self.status}",
                )

        # Check score condition
        if self.score_threshold is not None:
            if self.feature_name:
                # Check specific feature
                feature_report = next(
                    (f for f in report.feature_reports if f.feature_name == self.feature_name),
                    None,
                )
                if not feature_report:
                    return TriggerResult(
                        triggered=False,
                        reason=f"Feature {self.feature_name} not in report",
                    )
                score = feature_report.drift_score
            else:
                score = report.overall_score

            threshold = self.feature_threshold or self.score_threshold
            if not self._compare(score, self.score_operator, threshold):
                return TriggerResult(
                    triggered=False,
                    reason=f"Score {score} does not meet condition {self.score_operator.value} {threshold}",
                )

        # Check sustained condition
        if self.sustained_minutes > 0:
            sustained = await self._check_sustained(storage, model_id)
            if not sustained:
                return TriggerResult(
                    triggered=False,
                    reason=f"Condition not sustained for {self.sustained_minutes} minutes",
                )

        return TriggerResult(
            triggered=True,
            reason=f"Drift detected: score={report.overall_score}, status={report.overall_status}",
            context={
                "model_id": model_id,
                "drift_score": report.overall_score,
                "drift_status": report.overall_status,
                "report_id": report.report_id,
                "report_timestamp": report.timestamp.isoformat(),
            },
        )

    async def _check_sustained(self, storage: Any, model_id: str) -> bool:
        """Check if condition has been sustained."""
        cutoff = datetime.utcnow() - timedelta(minutes=self.sustained_minutes)
        reports = await storage.get_drift_reports(
            model_id=model_id,
            start_time=cutoff,
        )

        if not reports:
            return False

        # Check all reports meet condition
        for report in reports:
            if self.status and report.overall_status not in self.status:
                return False
            if self.score_threshold is not None:
                if not self._compare(report.overall_score, self.score_operator, self.score_threshold):
                    return False

        return True


@dataclass
class AlertTrigger(Trigger):
    """Trigger based on alert conditions.

    Fires when alerts match specified criteria.

    Example:
        ```python
        trigger = AlertTrigger(
            severity=["critical"],
            min_count=3,
            window_minutes=30,
        )
        ```
    """

    # Severity filter
    severity: list[str] | None = None

    # Count conditions
    min_count: int = 1
    max_count: int | None = None

    # Time window
    window_minutes: int = 60

    # Alert type filter
    alert_types: list[str] | None = None

    # Acknowledgment filter
    unacknowledged_only: bool = True

    async def evaluate(
        self,
        storage: Any,
        model_id: str | None = None,
    ) -> TriggerResult:
        """Evaluate alert trigger."""
        # Get alerts
        alerts = await storage.get_active_alerts(model_id)

        # Apply time window filter
        cutoff = datetime.utcnow() - timedelta(minutes=self.window_minutes)
        alerts = [a for a in alerts if a.timestamp >= cutoff]

        # Apply severity filter
        if self.severity:
            alerts = [a for a in alerts if a.severity in self.severity]

        # Apply type filter
        if self.alert_types:
            alerts = [
                a for a in alerts
                if a.metadata.get("alert_type") in self.alert_types
            ]

        # Apply acknowledgment filter
        if self.unacknowledged_only:
            alerts = [a for a in alerts if not a.acknowledged]

        # Check count conditions
        count = len(alerts)

        if count < self.min_count:
            return TriggerResult(
                triggered=False,
                reason=f"Alert count {count} < min_count {self.min_count}",
            )

        if self.max_count is not None and count > self.max_count:
            return TriggerResult(
                triggered=False,
                reason=f"Alert count {count} > max_count {self.max_count}",
            )

        return TriggerResult(
            triggered=True,
            reason=f"{count} alerts matching criteria",
            context={
                "model_id": model_id,
                "alert_count": count,
                "alert_ids": [a.alert_id for a in alerts[:10]],
                "severities": list(set(a.severity for a in alerts)),
            },
        )


@dataclass
class MetricTrigger(Trigger):
    """Trigger based on metric thresholds.

    Fires when metrics meet specified conditions.

    Example:
        ```python
        trigger = MetricTrigger(
            metric_name="prediction_latency_p99",
            threshold=500,
            operator=TriggerOperator.GT,
        )
        ```
    """

    metric_name: str = ""
    threshold: float = 0
    operator: TriggerOperator = TriggerOperator.GT

    # Aggregation settings
    aggregation: str = "latest"  # latest, avg, min, max, sum
    window_minutes: int = 5

    # Rate of change trigger
    rate_of_change: float | None = None  # Percentage change

    async def evaluate(
        self,
        storage: Any,
        model_id: str | None = None,
    ) -> TriggerResult:
        """Evaluate metric trigger."""
        if not self.metric_name:
            return TriggerResult(triggered=False, reason="No metric specified")

        # Get metric value
        if self.aggregation == "latest":
            metrics = await storage.get_model_metrics(model_id)
            value = metrics.get(self.metric_name)
        else:
            # Get aggregated value
            cutoff = datetime.utcnow() - timedelta(minutes=self.window_minutes)
            metrics = await storage.get_metric_history(
                model_id=model_id,
                metric_name=self.metric_name,
                start_time=cutoff,
            )

            if not metrics:
                return TriggerResult(
                    triggered=False,
                    reason=f"No metric data for {self.metric_name}",
                )

            values = [m["value"] for m in metrics]
            value = self._aggregate(values, self.aggregation)

        if value is None:
            return TriggerResult(
                triggered=False,
                reason=f"Metric {self.metric_name} not found",
            )

        # Check threshold
        if not self._compare(value, self.operator, self.threshold):
            return TriggerResult(
                triggered=False,
                reason=f"Metric {self.metric_name}={value} does not meet {self.operator.value} {self.threshold}",
            )

        # Check rate of change if configured
        if self.rate_of_change is not None:
            previous = await self._get_previous_value(storage, model_id)
            if previous is not None:
                change = ((value - previous) / previous) * 100 if previous != 0 else 0
                if abs(change) < abs(self.rate_of_change):
                    return TriggerResult(
                        triggered=False,
                        reason=f"Rate of change {change:.1f}% < threshold {self.rate_of_change}%",
                    )

        return TriggerResult(
            triggered=True,
            reason=f"Metric {self.metric_name}={value} meets {self.operator.value} {self.threshold}",
            context={
                "model_id": model_id,
                "metric_name": self.metric_name,
                "metric_value": value,
                "threshold": self.threshold,
                "operator": self.operator.value,
            },
        )

    def _aggregate(self, values: list[float], method: str) -> float | None:
        """Aggregate metric values."""
        if not values:
            return None

        if method == "avg":
            return sum(values) / len(values)
        elif method == "min":
            return min(values)
        elif method == "max":
            return max(values)
        elif method == "sum":
            return sum(values)
        else:
            return values[-1]  # latest

    async def _get_previous_value(
        self,
        storage: Any,
        model_id: str | None,
    ) -> float | None:
        """Get previous metric value for rate of change calculation."""
        cutoff = datetime.utcnow() - timedelta(minutes=self.window_minutes * 2)
        end = datetime.utcnow() - timedelta(minutes=self.window_minutes)

        metrics = await storage.get_metric_history(
            model_id=model_id,
            metric_name=self.metric_name,
            start_time=cutoff,
            end_time=end,
        )

        if metrics:
            return self._aggregate([m["value"] for m in metrics], self.aggregation)
        return None


@dataclass
class CompositeTrigger(Trigger):
    """Trigger combining multiple triggers with logical operators.

    Example:
        ```python
        trigger = CompositeTrigger(
            operator=LogicalOperator.AND,
            triggers=[
                DriftTrigger(score_threshold=0.3),
                AlertTrigger(severity=["critical"]),
            ],
        )
        ```
    """

    operator: LogicalOperator = LogicalOperator.AND
    triggers: list[Trigger] = field(default_factory=list)

    async def evaluate(
        self,
        storage: Any,
        model_id: str | None = None,
    ) -> TriggerResult:
        """Evaluate composite trigger."""
        if not self.triggers:
            return TriggerResult(triggered=False, reason="No triggers configured")

        results = []
        for trigger in self.triggers:
            result = await trigger.evaluate(storage, model_id)
            results.append(result)

        if self.operator == LogicalOperator.AND:
            triggered = all(r.triggered for r in results)
            reason = " AND ".join(r.reason for r in results)
        elif self.operator == LogicalOperator.OR:
            triggered = any(r.triggered for r in results)
            reason = " OR ".join(r.reason for r in results if r.triggered)
        elif self.operator == LogicalOperator.NOT:
            triggered = not results[0].triggered
            reason = f"NOT ({results[0].reason})"
        else:
            triggered = False
            reason = "Unknown operator"

        # Merge contexts
        context: dict[str, Any] = {}
        for r in results:
            if r.triggered:
                context.update(r.context)

        return TriggerResult(
            triggered=triggered,
            reason=reason,
            context=context,
        )


@dataclass
class ScheduleTrigger(Trigger):
    """Time-based trigger using cron expressions.

    Example:
        ```python
        trigger = ScheduleTrigger(
            cron_expression="0 * * * *",  # Every hour
        )
        ```
    """

    cron_expression: str = ""
    timezone: str = "UTC"

    async def evaluate(
        self,
        storage: Any,
        model_id: str | None = None,
    ) -> TriggerResult:
        """Evaluate schedule trigger."""
        if not self.cron_expression:
            return TriggerResult(triggered=False, reason="No cron expression")

        try:
            from croniter import croniter

            now = datetime.utcnow()
            cron = croniter(self.cron_expression, now - timedelta(minutes=1))
            next_run = cron.get_next(datetime)

            # Check if we're within 1 minute of scheduled time
            diff = abs((next_run - now).total_seconds())
            triggered = diff < 60

            return TriggerResult(
                triggered=triggered,
                reason=f"Schedule: {self.cron_expression}" if triggered else "Not scheduled",
                context={
                    "cron_expression": self.cron_expression,
                    "next_run": next_run.isoformat(),
                },
            )
        except ImportError:
            return TriggerResult(
                triggered=False,
                reason="croniter not installed",
            )


def create_trigger_from_config(config: dict[str, Any]) -> Trigger:
    """Create trigger from configuration dictionary.

    Args:
        config: Trigger configuration.

    Returns:
        Trigger instance.
    """
    trigger_type = config.get("type", "drift")

    if trigger_type == "drift":
        return DriftTrigger(
            score_threshold=config.get("score_threshold"),
            score_operator=TriggerOperator(config.get("score_operator", "gte")),
            status=config.get("status"),
            feature_name=config.get("feature_name"),
            sustained_minutes=config.get("sustained_minutes", 0),
            within_minutes=config.get("within_minutes", 60),
        )
    elif trigger_type == "alert":
        return AlertTrigger(
            severity=config.get("severity"),
            min_count=config.get("min_count", 1),
            window_minutes=config.get("window_minutes", 60),
            unacknowledged_only=config.get("unacknowledged_only", True),
        )
    elif trigger_type == "metric":
        return MetricTrigger(
            metric_name=config.get("metric_name", ""),
            threshold=config.get("threshold", 0),
            operator=TriggerOperator(config.get("operator", "gt")),
            aggregation=config.get("aggregation", "latest"),
            window_minutes=config.get("window_minutes", 5),
        )
    elif trigger_type == "composite":
        triggers = [
            create_trigger_from_config(t) for t in config.get("triggers", [])
        ]
        return CompositeTrigger(
            operator=LogicalOperator(config.get("operator", "and")),
            triggers=triggers,
        )
    elif trigger_type == "schedule":
        return ScheduleTrigger(
            cron_expression=config.get("cron_expression", ""),
            timezone=config.get("timezone", "UTC"),
        )
    else:
        raise ValueError(f"Unknown trigger type: {trigger_type}")

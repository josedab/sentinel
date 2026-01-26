# ADR-0009: Rule-Based Remediation Engine

## Status

Accepted

## Date

2024-04-15

## Context

When drift is detected in production ML systems, teams often follow predictable runbooks:
1. Update reference data to reflect new patterns
2. Rollback to a previous model version
3. Scale infrastructure to handle load
4. Notify on-call engineers
5. Trigger external workflows

Manual execution of these steps introduces delays:
- **Mean Time to Detect (MTTD)**: Drift may go unnoticed for hours
- **Mean Time to Respond (MTTR)**: Manual intervention requires human availability
- **Consistency**: Humans may skip steps or make errors under pressure

However, fully automated remediation carries risks:
- Automation can cause cascading failures
- Some actions are destructive (rollback, disable model)
- Incorrect automation can worsen the situation

### Requirements

- Automate common remediation patterns
- Support approval workflows for high-risk actions
- Prevent automation "storms" through rate limiting
- Enable dry-run testing of rules
- Provide full audit trail of actions taken

## Decision

We implement a **rule-based remediation engine** with declarative configuration, safeguards, and approval workflows.

### Core Components

```python
@dataclass
class RemediationRule:
    rule_id: str
    name: str
    description: str

    # Trigger configuration
    trigger_type: str  # "drift", "alert", "metric", "schedule"
    trigger_config: dict[str, Any]

    # Target selection
    model_selector: dict[str, Any]  # Label-based selection

    # Actions to execute (in order)
    actions: list[RemediationAction]

    # Safeguards
    enabled: bool = True
    dry_run: bool = False
    cooldown_seconds: int = 900  # 15 minutes
    max_executions_per_hour: int = 4
    require_approval: bool = False
    auto_approve_after_seconds: int | None = None
    approvers: list[str] = field(default_factory=list)

    # Notifications
    notify_on_trigger: list[str] = field(default_factory=list)
    notify_on_success: list[str] = field(default_factory=list)
    notify_on_failure: list[str] = field(default_factory=list)

@dataclass
class RemediationAction:
    action_type: str
    name: str
    config: dict[str, Any]
    timeout_seconds: int = 300
    retries: int = 0
    retry_delay_seconds: int = 10
```

### Trigger Types

#### 1. Drift Trigger

```python
class DriftTrigger:
    score_threshold: float = 0.3
    score_operator: TriggerOperator = TriggerOperator.GTE
    status: list[str] | None = None  # ["warning", "critical"]
    feature_name: str | None = None  # Specific feature
    sustained_minutes: int = 0  # Must persist
    within_minutes: int = 60  # Lookback window

# Example: Trigger on critical drift sustained for 10 minutes
trigger_config = {
    "threshold": 0.3,
    "status": "critical",
    "sustained_minutes": 10,
}
```

#### 2. Alert Trigger

```python
class AlertTrigger:
    severity: list[str] | None = None  # ["critical"]
    min_count: int = 1
    max_count: int | None = None
    window_minutes: int = 60
    alert_types: list[str] | None = None
    unacknowledged_only: bool = True

# Example: Trigger on 3+ critical alerts in 30 minutes
trigger_config = {
    "severity": ["critical"],
    "min_count": 3,
    "window_minutes": 30,
}
```

#### 3. Metric Trigger

```python
class MetricTrigger:
    metric_name: str
    threshold: float
    operator: TriggerOperator
    aggregation: str = "latest"  # avg, min, max, sum
    window_minutes: int = 5
    rate_of_change: float | None = None  # Percentage change

# Example: Trigger when latency P99 > 500ms
trigger_config = {
    "metric_name": "prediction_latency_p99",
    "threshold": 500,
    "operator": "gt",
    "aggregation": "avg",
    "window_minutes": 5,
}
```

#### 4. Composite Trigger

```python
class CompositeTrigger:
    operator: LogicalOperator  # AND, OR
    triggers: list[Trigger]

# Example: Drift AND high alert count
trigger_config = {
    "operator": "and",
    "triggers": [
        {"type": "drift", "threshold": 0.3},
        {"type": "alert", "severity": ["critical"], "min_count": 2},
    ],
}
```

### Action Types

| Action | Description | Risk Level |
|--------|-------------|------------|
| `update_reference` | Update reference distribution | Low |
| `notify` | Send notifications | Low |
| `webhook` | Call external webhook | Low |
| `scale_deployment` | Adjust replicas | Medium |
| `rollback_model` | Revert to previous version | High |
| `disable_model` | Stop serving predictions | High |
| `runbook` | Execute multi-step runbook | Variable |

#### Action Implementations

```python
class UpdateReferenceAction(ActionHandler):
    """Update reference data from recent predictions."""

    async def execute(self, context: ActionContext) -> ActionResult:
        predictions = await self.storage.get_predictions(
            model_id=context.model_id,
            start_time=context.start_time,
            end_time=context.end_time,
            limit=context.config.get("window_size", 10000),
        )

        await self.sentinel_client.update_reference(
            model_id=context.model_id,
            reference_data=self._extract_reference(predictions),
        )

        return ActionResult(success=True, message="Reference updated")

class RollbackModelAction(ActionHandler):
    """Rollback to previous model version."""

    async def execute(self, context: ActionContext) -> ActionResult:
        target_version = context.config.get("target_version")
        rollback_steps = context.config.get("rollback_steps", 1)

        if target_version:
            version = target_version
        else:
            versions = await self.get_model_versions(context.model_id)
            version = versions[-(rollback_steps + 1)]

        await self.deployment_client.rollback(context.model_id, version)
        return ActionResult(success=True, message=f"Rolled back to {version}")
```

### Remediation Engine

```python
class RemediationEngine:
    def __init__(
        self,
        storage: Storage,
        action_registry: dict[str, ActionHandler],
        notification_handler: Callable | None = None,
    ):
        self._rules: dict[str, RemediationRule] = {}
        self._execution_history: list[RemediationExecution] = []
        self._pending_approvals: dict[str, PendingApproval] = {}

    async def register_rule(self, rule: RemediationRule) -> None:
        """Register a remediation rule."""
        self._rules[rule.rule_id] = rule

    async def evaluate_triggers(self) -> list[TriggeredRule]:
        """Evaluate all rules and return those that triggered."""
        triggered = []
        for rule in self._rules.values():
            if await self._check_trigger(rule):
                if self._check_safeguards(rule):
                    triggered.append(rule)
        return triggered

    async def execute_rule(
        self,
        rule_id: str,
        context: dict[str, Any],
        force: bool = False,
    ) -> RemediationResult:
        """Execute a remediation rule."""
        rule = self._rules[rule_id]

        # Check safeguards
        if not force:
            if not self._check_cooldown(rule):
                return RemediationResult(skipped=True, reason="cooldown")
            if not self._check_rate_limit(rule):
                return RemediationResult(skipped=True, reason="rate_limit")

        # Handle approval workflow
        if rule.require_approval:
            return await self._request_approval(rule, context)

        # Execute actions
        return await self._execute_actions(rule, context)

    async def approve_execution(
        self,
        execution_id: str,
        approver: str,
    ) -> RemediationResult:
        """Approve a pending execution."""
        pending = self._pending_approvals.pop(execution_id)
        return await self._execute_actions(pending.rule, pending.context)

    async def start(self, evaluation_interval: int = 60) -> None:
        """Start background trigger evaluation."""
        while True:
            triggered = await self.evaluate_triggers()
            for rule in triggered:
                await self.execute_rule(rule.rule_id, {})
            await asyncio.sleep(evaluation_interval)
```

### Safeguards

#### Cooldown Period

Prevents rapid repeated executions:

```python
def _check_cooldown(self, rule: RemediationRule) -> bool:
    last_execution = self._get_last_execution(rule.rule_id)
    if last_execution is None:
        return True

    elapsed = (datetime.utcnow() - last_execution.timestamp).total_seconds()
    return elapsed >= rule.cooldown_seconds
```

#### Rate Limiting

Limits executions per time window:

```python
def _check_rate_limit(self, rule: RemediationRule) -> bool:
    recent = self._get_executions(
        rule_id=rule.rule_id,
        since=datetime.utcnow() - timedelta(hours=1),
    )
    return len(recent) < rule.max_executions_per_hour
```

#### Dry-Run Mode

Test rules without executing actions:

```python
if rule.dry_run:
    logger.info(f"DRY RUN: Would execute {rule.name}")
    return RemediationResult(
        success=True,
        dry_run=True,
        actions_would_execute=[a.name for a in rule.actions],
    )
```

#### Approval Workflows

Require human approval for high-risk actions:

```python
async def _request_approval(
    self,
    rule: RemediationRule,
    context: dict,
) -> RemediationResult:
    execution_id = str(uuid4())

    self._pending_approvals[execution_id] = PendingApproval(
        execution_id=execution_id,
        rule=rule,
        context=context,
        requested_at=datetime.utcnow(),
        expires_at=datetime.utcnow() + timedelta(hours=1),
    )

    # Notify approvers
    await self._notify_approvers(rule, execution_id)

    return RemediationResult(
        pending_approval=True,
        execution_id=execution_id,
    )
```

## Consequences

### Positive

- **Reduced MTTR**: Automation responds faster than humans
- **Consistency**: Same response every time
- **Auditability**: Full record of actions and decisions
- **Safety**: Safeguards prevent automation accidents
- **Flexibility**: Declarative rules easy to modify

### Negative

- **Complexity**: Significant code for rule evaluation and execution
- **Risk**: Misconfigured rules can cause harm
- **Testing**: Hard to test all edge cases
- **Dependencies**: May need external clients (Kubernetes, deployment APIs)

### Mitigations

- **Dry-run first**: Always test rules in dry-run mode
- **Start with notifications**: Begin with notify-only rules
- **Conservative defaults**: Low rate limits, long cooldowns
- **Approval for destructive actions**: Require approval for rollback/disable
- **Comprehensive logging**: Log all decisions and actions

## Alternatives Considered

### Manual Runbooks Only

**Rejected** because:
- Slow response times
- Human error under pressure
- Inconsistent execution

### Event-Driven (Webhooks Only)

**Considered** because:
- Simple to implement
- Delegates logic to external systems

**Rejected** because:
- No built-in safeguards
- Logic scattered across systems
- Harder to audit

### Workflow Engines (Temporal, Airflow)

**Considered** because:
- Mature workflow execution
- Built-in retry and state management

**Rejected** because:
- Heavy infrastructure dependency
- Overkill for simple rules
- May integrate later for complex runbooks

### Machine Learning for Remediation

**Considered for future** because:
- Could learn optimal responses
- Adapt to patterns

**Not implemented** because:
- Insufficient training data initially
- Hard to explain decisions
- Safety-critical domain

## Example Rules

### Auto-Update Reference on Drift

```python
rule = RemediationRule(
    rule_id="auto-update-reference",
    name="Auto Update Reference on Critical Drift",
    trigger_type="drift",
    trigger_config={"threshold": 0.3, "status": "critical"},
    actions=[
        RemediationAction(
            action_type="update_reference",
            name="Update to recent predictions",
            config={"window_size": 10000},
        ),
        RemediationAction(
            action_type="notify",
            name="Notify team",
            config={"channels": ["slack-ml-alerts"]},
        ),
    ],
    cooldown_seconds=900,
)
```

### Escalate Persistent Drift

```python
rule = RemediationRule(
    rule_id="escalate-persistent-drift",
    name="Escalate Persistent Critical Drift",
    trigger_type="drift",
    trigger_config={
        "threshold": 0.4,
        "sustained_minutes": 30,
    },
    actions=[
        RemediationAction(
            action_type="notify",
            name="Page on-call",
            config={
                "channels": ["pagerduty-ml-oncall"],
                "severity": "critical",
            },
        ),
    ],
    cooldown_seconds=3600,  # 1 hour
)
```

## References

- [Site Reliability Engineering - Automation](https://sre.google/sre-book/automation-at-google/)
- [PagerDuty Incident Response](https://response.pagerduty.com/)
- [Event-Driven Architecture](https://martinfowler.com/articles/201701-event-driven.html)

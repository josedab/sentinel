# Remediation Reference

This reference document provides detailed information about Sentinel's automated remediation capabilities.

## Core Components

### RemediationStatus Enum

```python
from sentinel.remediation.engine import RemediationStatus

class RemediationStatus(str, Enum):
    PENDING = "pending"       # Awaiting execution or approval
    APPROVED = "approved"     # Approved, ready to execute
    EXECUTING = "executing"   # Currently executing
    SUCCESS = "success"       # Completed successfully
    FAILED = "failed"         # Execution failed
    CANCELLED = "cancelled"   # Cancelled or rejected
    SKIPPED = "skipped"       # Skipped (cooldown, disabled, etc.)
```

### ApprovalStatus Enum

```python
from sentinel.remediation.engine import ApprovalStatus

class ApprovalStatus(str, Enum):
    NOT_REQUIRED = "not_required"  # No approval needed
    PENDING = "pending"            # Awaiting approval
    APPROVED = "approved"          # Manually approved
    REJECTED = "rejected"          # Manually rejected
    AUTO_APPROVED = "auto_approved" # Auto-approved after timeout
```

### RemediationAction Class

```python
from sentinel.remediation.engine import RemediationAction

@dataclass
class RemediationAction:
    action_type: str              # Handler type (e.g., "update_reference")
    name: str                     # Display name
    config: dict[str, Any] = {}   # Action configuration
    description: str = ""         # Description
    timeout_seconds: int = 300    # Execution timeout
    retries: int = 3              # Number of retries
    retry_delay_seconds: int = 30 # Delay between retries
```

### RemediationResult Class

```python
from sentinel.remediation.engine import RemediationResult

@dataclass
class RemediationResult:
    execution_id: str                              # Unique execution ID
    rule_id: str                                   # Rule that was executed
    status: RemediationStatus                      # Current status
    started_at: datetime                           # Start time
    completed_at: datetime | None = None           # Completion time
    action_results: list[dict[str, Any]] = []     # Per-action results
    error: str | None = None                       # Error message if failed
    metadata: dict[str, Any] = {}                  # Additional metadata
```

### RemediationRule Class

```python
from sentinel.remediation.engine import RemediationRule

@dataclass
class RemediationRule:
    rule_id: str                                   # Unique rule ID
    name: str                                      # Display name
    description: str = ""                          # Description

    # Trigger configuration
    trigger_type: str = "drift"                    # drift, alert, metric
    trigger_config: dict[str, Any] = {}            # Trigger-specific config

    # Target selection
    model_selector: dict[str, Any] = {}            # Label selector for models

    # Actions to execute
    actions: list[RemediationAction] = []          # Ordered action list

    # Approval settings
    require_approval: bool = False                 # Require manual approval
    auto_approve_after_seconds: int | None = None  # Auto-approve timeout
    approvers: list[str] = []                      # Authorized approvers

    # Execution settings
    enabled: bool = True                           # Rule enabled
    dry_run: bool = False                          # Log only, don't execute
    cooldown_seconds: int = 900                    # Cooldown period
    max_executions_per_hour: int = 4               # Rate limit

    # Notification settings
    notify_on_trigger: list[str] = []              # Channels for trigger
    notify_on_success: list[str] = []              # Channels for success
    notify_on_failure: list[str] = []              # Channels for failure

    # Metadata
    created_at: datetime                           # Creation time
    updated_at: datetime                           # Last update
    tags: dict[str, str] = {}                      # Tags/labels
```

## RemediationEngine API

### Initialization

```python
from sentinel.remediation import RemediationEngine
from sentinel.remediation.actions import create_action_registry

registry = create_action_registry(
    sentinel_client=client,
    alert_manager=alert_mgr,
    k8s_client=k8s,
    deployment_client=deploy,
)

engine = RemediationEngine(
    storage=storage,
    action_registry=registry,
    notification_handler=notify_fn,
)
```

### Start/Stop

```python
# Start engine with evaluation interval
await engine.start(evaluation_interval=60)  # Check every 60 seconds

# Stop engine
await engine.stop()
```

### Rule Management

```python
# Register a rule
await engine.register_rule(rule)

# Unregister a rule
await engine.unregister_rule(rule_id)

# Manual trigger
result = await engine.trigger_rule(
    rule_id="my-rule",
    context={"model_id": "model-123"},
    force=False,  # Respect cooldown/rate limits
)
```

### Approval Management

```python
# Approve pending execution
result = await engine.approve_execution(
    execution_id="exec-123",
    approver="admin@example.com",
)

# Reject pending execution
result = await engine.reject_execution(
    execution_id="exec-123",
    rejector="admin@example.com",
    reason="Not needed",
)
```

## Trigger Classes

### DriftTrigger

```python
from sentinel.remediation.triggers import DriftTrigger, TriggerOperator

@dataclass
class DriftTrigger(Trigger):
    score_threshold: float | None = None
    score_operator: TriggerOperator = TriggerOperator.GTE
    status: list[str] | None = None
    feature_name: str | None = None
    feature_threshold: float | None = None
    sustained_minutes: int = 0
    within_minutes: int = 60
```

### AlertTrigger

```python
from sentinel.remediation.triggers import AlertTrigger

@dataclass
class AlertTrigger(Trigger):
    severity: list[str] | None = None
    min_count: int = 1
    max_count: int | None = None
    window_minutes: int = 60
    alert_types: list[str] | None = None
    unacknowledged_only: bool = True
```

### MetricTrigger

```python
from sentinel.remediation.triggers import MetricTrigger

@dataclass
class MetricTrigger(Trigger):
    metric_name: str = ""
    threshold: float = 0
    operator: TriggerOperator = TriggerOperator.GT
    aggregation: str = "latest"  # latest, avg, min, max, sum
    window_minutes: int = 5
    rate_of_change: float | None = None
```

### CompositeTrigger

```python
from sentinel.remediation.triggers import CompositeTrigger, LogicalOperator

@dataclass
class CompositeTrigger(Trigger):
    operator: LogicalOperator = LogicalOperator.AND
    triggers: list[Trigger] = field(default_factory=list)
```

### ScheduleTrigger

```python
from sentinel.remediation.triggers import ScheduleTrigger

@dataclass
class ScheduleTrigger(Trigger):
    cron_expression: str = ""
    timezone: str = "UTC"
```

### TriggerOperator Enum

```python
class TriggerOperator(str, Enum):
    GT = "gt"           # Greater than
    GTE = "gte"         # Greater than or equal
    LT = "lt"           # Less than
    LTE = "lte"         # Less than or equal
    EQ = "eq"           # Equal
    NE = "ne"           # Not equal
    IN = "in"           # In list
    NOT_IN = "not_in"   # Not in list
    CONTAINS = "contains"
    MATCHES = "matches" # Regex match
```

### LogicalOperator Enum

```python
class LogicalOperator(str, Enum):
    AND = "and"
    OR = "or"
    NOT = "not"
```

### TriggerResult Class

```python
@dataclass
class TriggerResult:
    triggered: bool
    reason: str = ""
    context: dict[str, Any] = field(default_factory=dict)
    evaluated_at: datetime = field(default_factory=datetime.utcnow)
```

## Action Handlers

### ActionHandler Base Class

```python
from sentinel.remediation.actions import ActionHandler

class ActionHandler(ABC):
    @property
    @abstractmethod
    def action_type(self) -> str:
        """Return action type identifier."""
        pass

    @abstractmethod
    async def execute(
        self,
        config: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Execute the action."""
        pass

    async def validate_config(self, config: dict[str, Any]) -> list[str]:
        """Validate configuration. Returns list of errors."""
        return []
```

### Built-in Actions

#### UpdateReferenceAction

```python
class UpdateReferenceAction(ActionHandler):
    action_type = "update_reference"

    # Config options:
    # - window_size: int = 10000
    # - source: str = "recent_predictions" | "storage"
    # - exclude_period_minutes: int = 60
    # - min_samples: int = 100
    # - storage_path: str (if source="storage")
```

#### RollbackModelAction

```python
class RollbackModelAction(ActionHandler):
    action_type = "rollback_model"

    # Config options:
    # - target_version: str (specific version)
    # - rollback_steps: int = 1 (N versions back)
```

#### ScaleDeploymentAction

```python
class ScaleDeploymentAction(ActionHandler):
    action_type = "scale_deployment"

    # Config options:
    # - deployment_name: str (required)
    # - namespace: str = "default"
    # - replicas: int (absolute)
    # - scale_by: int (relative +N or -N)
    # - webhook_url: str (alternative to k8s)
```

#### NotifyAction

```python
class NotifyAction(ActionHandler):
    action_type = "notify"

    # Config options:
    # - channels: list[str]
    # - title: str
    # - message: str (supports {variable} templates)
    # - severity: str = "info"
```

#### WebhookAction

```python
class WebhookAction(ActionHandler):
    action_type = "webhook"

    # Config options:
    # - url: str (required)
    # - method: str = "POST"
    # - headers: dict[str, str]
    # - body_template: dict (JSON template)
    # - timeout_seconds: int = 30
```

#### RunbookAction

```python
class RunbookAction(ActionHandler):
    action_type = "runbook"

    # Config options:
    # - steps: list[dict] with action, config, name
    # - stop_on_failure: bool = True
```

#### DisableModelAction

```python
class DisableModelAction(ActionHandler):
    action_type = "disable_model"

    # Config options:
    # - reason: str
    # - duration_minutes: int (optional auto-reenable)
```

### Creating Action Registry

```python
from sentinel.remediation.actions import create_action_registry

registry = create_action_registry(
    sentinel_client=client,      # For update_reference, disable_model
    alert_manager=alert_mgr,     # For notify
    k8s_client=k8s,              # For scale_deployment (k8s)
    deployment_client=deploy,    # For rollback_model
)

# Webhook and runbook actions are always included
```

### Custom Action Handler

```python
from sentinel.remediation.actions import ActionHandler

class MyCustomAction(ActionHandler):
    @property
    def action_type(self) -> str:
        return "my_custom_action"

    async def execute(
        self,
        config: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        # Your implementation
        return {"success": True, "data": "..."}

    async def validate_config(self, config: dict[str, Any]) -> list[str]:
        errors = []
        if "required_field" not in config:
            errors.append("required_field is required")
        return errors

# Add to registry
registry["my_custom_action"] = MyCustomAction()
```

## Configuration Factory

### Create Trigger from Config

```python
from sentinel.remediation.triggers import create_trigger_from_config

# Drift trigger
trigger = create_trigger_from_config({
    "type": "drift",
    "score_threshold": 0.3,
    "score_operator": "gte",
    "status": ["critical"],
    "sustained_minutes": 5,
})

# Alert trigger
trigger = create_trigger_from_config({
    "type": "alert",
    "severity": ["critical"],
    "min_count": 3,
    "window_minutes": 30,
})

# Composite trigger
trigger = create_trigger_from_config({
    "type": "composite",
    "operator": "and",
    "triggers": [
        {"type": "drift", "score_threshold": 0.3},
        {"type": "alert", "severity": ["critical"]},
    ],
})
```

## See Also

- [Automated Remediation Guide](../guides/automated-remediation.md)
- [API Reference](../api-reference/remediation.md)
- [Alerting Setup](../guides/alerting-setup.md)

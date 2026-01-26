# Automated Remediation

Sentinel's automated remediation system enables automatic responses to drift detection, alerts, and metric thresholds. This guide covers configuring triggers, actions, and approval workflows.

## Overview

The remediation engine monitors for configured conditions and executes predefined actions automatically:

- **Triggers** - Define when remediation should occur (drift, alerts, metrics, schedules)
- **Actions** - Define what should happen (update reference, rollback, scale, notify, webhook)
- **Rules** - Combine triggers and actions with approval workflows
- **Safeguards** - Cooldowns, rate limits, and approval requirements

```mermaid
sequenceDiagram
    participant Monitor as Drift Monitor
    participant Engine as Remediation Engine
    participant Trigger as Trigger Evaluator
    participant Approval as Approval System
    participant Action as Action Handler
    participant Target as Target System

    Monitor->>Engine: Drift detected
    Engine->>Trigger: Evaluate conditions
    Trigger-->>Engine: Triggered: true

    alt Requires Approval
        Engine->>Approval: Request approval
        Approval-->>Engine: Approved
    end

    Engine->>Action: Execute action
    Action->>Target: Perform remediation
    Target-->>Action: Result
    Action-->>Engine: Success
    Engine->>Engine: Record & notify
```

## Quick Start

### Basic Setup

```python
from sentinel.remediation import RemediationEngine, RemediationRule, RemediationAction
from sentinel.remediation.actions import create_action_registry

# Create action registry with your clients
registry = create_action_registry(
    sentinel_client=sentinel_client,
    alert_manager=alert_manager,
)

# Initialize engine
engine = RemediationEngine(
    storage=storage,
    action_registry=registry,
    notification_handler=notify_fn,
)

# Define a remediation rule
rule = RemediationRule(
    rule_id="auto-update-reference",
    name="Auto Update Reference on Critical Drift",
    description="Automatically update reference data when critical drift is detected",

    # Trigger conditions
    trigger_type="drift",
    trigger_config={
        "threshold": 0.3,
        "status": "critical",
    },

    # Target models
    model_selector={"matchLabels": {"environment": "production"}},

    # Actions to execute
    actions=[
        RemediationAction(
            action_type="update_reference",
            name="Update to recent predictions",
            config={
                "window_size": 10000,
                "exclude_period_minutes": 60,
            },
        ),
        RemediationAction(
            action_type="notify",
            name="Notify team",
            config={
                "channels": ["slack-ml-alerts"],
                "title": "Reference Data Updated",
                "message": "Model {model_id} reference data updated due to drift score {drift_score}",
            },
        ),
    ],

    # Safeguards
    cooldown_seconds=900,  # 15 minutes
    max_executions_per_hour=4,
)

# Register and start
await engine.register_rule(rule)
await engine.start()
```

## Triggers

### Drift Trigger

Fires based on drift detection results.

```python
from sentinel.remediation.triggers import DriftTrigger, TriggerOperator

trigger = DriftTrigger(
    # Score-based condition
    score_threshold=0.3,
    score_operator=TriggerOperator.GTE,

    # Status-based condition (alternative)
    status=["warning", "critical"],

    # Feature-specific (optional)
    feature_name="age",
    feature_threshold=0.4,

    # Timing conditions
    sustained_minutes=5,  # Must persist for 5 minutes
    within_minutes=60,    # Look at last 60 minutes
)
```

**Configuration options:**

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `score_threshold` | float | None | Drift score threshold |
| `score_operator` | TriggerOperator | GTE | Comparison operator |
| `status` | list[str] | None | Drift status filter |
| `feature_name` | str | None | Specific feature to check |
| `sustained_minutes` | int | 0 | Required sustained duration |
| `within_minutes` | int | 60 | Lookback window |

### Alert Trigger

Fires based on alert conditions.

```python
from sentinel.remediation.triggers import AlertTrigger

trigger = AlertTrigger(
    # Severity filter
    severity=["critical"],

    # Count conditions
    min_count=3,
    max_count=None,

    # Time window
    window_minutes=30,

    # Type filter
    alert_types=["drift", "prediction_spike"],

    # Only unacknowledged
    unacknowledged_only=True,
)
```

**Configuration options:**

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `severity` | list[str] | None | Alert severity filter |
| `min_count` | int | 1 | Minimum matching alerts |
| `max_count` | int | None | Maximum matching alerts |
| `window_minutes` | int | 60 | Time window to check |
| `alert_types` | list[str] | None | Alert type filter |
| `unacknowledged_only` | bool | True | Only count unacknowledged |

### Metric Trigger

Fires based on metric thresholds.

```python
from sentinel.remediation.triggers import MetricTrigger, TriggerOperator

trigger = MetricTrigger(
    metric_name="prediction_latency_p99",
    threshold=500,
    operator=TriggerOperator.GT,

    # Aggregation
    aggregation="avg",  # latest, avg, min, max, sum
    window_minutes=5,

    # Rate of change (optional)
    rate_of_change=50,  # 50% change triggers
)
```

**Configuration options:**

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `metric_name` | str | Required | Metric to monitor |
| `threshold` | float | Required | Threshold value |
| `operator` | TriggerOperator | GT | Comparison operator |
| `aggregation` | str | "latest" | Aggregation method |
| `window_minutes` | int | 5 | Aggregation window |
| `rate_of_change` | float | None | Percentage change threshold |

### Composite Trigger

Combines multiple triggers with logical operators.

```python
from sentinel.remediation.triggers import CompositeTrigger, LogicalOperator

# Both conditions must be true
trigger = CompositeTrigger(
    operator=LogicalOperator.AND,
    triggers=[
        DriftTrigger(score_threshold=0.3),
        AlertTrigger(severity=["critical"], min_count=2),
    ],
)

# Either condition triggers
trigger = CompositeTrigger(
    operator=LogicalOperator.OR,
    triggers=[
        DriftTrigger(score_threshold=0.5),
        MetricTrigger(metric_name="error_rate", threshold=0.1, operator=TriggerOperator.GT),
    ],
)
```

### Schedule Trigger

Time-based trigger using cron expressions.

```python
from sentinel.remediation.triggers import ScheduleTrigger

# Daily at midnight
trigger = ScheduleTrigger(
    cron_expression="0 0 * * *",
    timezone="UTC",
)

# Every 6 hours
trigger = ScheduleTrigger(
    cron_expression="0 */6 * * *",
)
```

## Actions

### Update Reference

Updates the reference distribution for drift detection.

```python
action = RemediationAction(
    action_type="update_reference",
    name="Update reference data",
    config={
        "window_size": 10000,      # Number of predictions
        "source": "recent_predictions",  # or "storage"
        "exclude_period_minutes": 60,    # Exclude recent data
        "min_samples": 100,        # Minimum samples required
        "storage_path": "s3://...",  # If source is "storage"
    },
)
```

### Rollback Model

Rolls back a model deployment.

```python
action = RemediationAction(
    action_type="rollback_model",
    name="Rollback to previous version",
    config={
        "target_version": "v1.2.3",  # Specific version
        # OR
        "rollback_steps": 1,         # N versions back
    },
)
```

### Scale Deployment

Scales Kubernetes deployments.

```python
action = RemediationAction(
    action_type="scale_deployment",
    name="Scale up on load",
    config={
        "deployment_name": "ml-inference",
        "namespace": "production",
        "replicas": 5,           # Absolute count
        # OR
        "scale_by": 2,           # Relative change (+N or -N)

        # Alternative: webhook-based scaling
        "webhook_url": "https://scaling-api.example.com/scale",
    },
)
```

### Notify

Sends notifications to configured channels.

```python
action = RemediationAction(
    action_type="notify",
    name="Notify ML team",
    config={
        "channels": ["slack-ml-alerts", "email-oncall"],
        "title": "Remediation Executed: {model_id}",
        "message": "Drift score: {drift_score}\nAction: Reference data updated",
        "severity": "warning",  # info, warning, critical
    },
)
```

**Template variables:**
- `{model_id}` - Model identifier
- `{drift_score}` - Current drift score
- `{drift_status}` - Current drift status
- `{alert_count}` - Number of alerts
- `{metric_value}` - Metric value that triggered

### Webhook

Calls external webhooks.

```python
action = RemediationAction(
    action_type="webhook",
    name="Trigger external workflow",
    config={
        "url": "https://api.example.com/workflow",
        "method": "POST",  # POST, PUT
        "headers": {
            "Authorization": "Bearer ${WEBHOOK_TOKEN}",
            "Content-Type": "application/json",
        },
        "body_template": {
            "model_id": "{model_id}",
            "drift_score": "{drift_score}",
            "action": "remediation_triggered",
        },
        "timeout_seconds": 30,
    },
)
```

### Runbook

Executes a sequence of actions.

```python
action = RemediationAction(
    action_type="runbook",
    name="Full remediation workflow",
    config={
        "steps": [
            {
                "name": "Notify start",
                "action": "notify",
                "config": {
                    "channels": ["slack-ml-alerts"],
                    "message": "Starting remediation for {model_id}",
                },
            },
            {
                "name": "Update reference",
                "action": "update_reference",
                "config": {"window_size": 10000},
            },
            {
                "name": "Notify completion",
                "action": "notify",
                "config": {
                    "channels": ["slack-ml-alerts"],
                    "message": "Remediation complete for {model_id}",
                },
            },
        ],
        "stop_on_failure": True,
    },
)
```

### Disable Model

Temporarily disables a model from serving.

```python
action = RemediationAction(
    action_type="disable_model",
    name="Disable model temporarily",
    config={
        "reason": "Critical drift detected - awaiting investigation",
        "duration_minutes": 60,  # Auto re-enable after 60 minutes
    },
)
```

## Rules

### Rule Configuration

```python
rule = RemediationRule(
    rule_id="unique-rule-id",
    name="Human-readable name",
    description="Detailed description",

    # Trigger configuration
    trigger_type="drift",  # drift, alert, metric
    trigger_config={...},

    # Target selection
    model_selector={
        "matchLabels": {
            "environment": "production",
            "team": "ml-platform",
        },
    },

    # Actions to execute (in order)
    actions=[...],

    # Approval settings
    require_approval=False,
    auto_approve_after_seconds=300,  # Auto-approve after 5 minutes
    approvers=["user@example.com"],

    # Execution settings
    enabled=True,
    dry_run=False,  # Log but don't execute
    cooldown_seconds=900,
    max_executions_per_hour=4,

    # Notifications
    notify_on_trigger=["slack-ml-alerts"],
    notify_on_success=["slack-ml-alerts"],
    notify_on_failure=["slack-ml-alerts", "pagerduty-ml"],

    # Metadata
    tags={"owner": "ml-platform", "severity": "high"},
)
```

### Model Selector

Target specific models using labels:

```python
# All models with these labels
model_selector = {
    "matchLabels": {
        "environment": "production",
        "team": "recommendations",
    },
}

# Empty selector targets all models
model_selector = {}
```

## Approval Workflows

### Require Manual Approval

```python
rule = RemediationRule(
    rule_id="high-risk-remediation",
    name="High Risk Remediation",
    trigger_type="drift",
    trigger_config={"threshold": 0.5},
    actions=[
        RemediationAction(
            action_type="rollback_model",
            name="Rollback deployment",
            config={"rollback_steps": 1},
        ),
    ],

    # Require approval before execution
    require_approval=True,
    approvers=["ml-lead@example.com", "ops-oncall@example.com"],
)
```

### Approve/Reject Execution

```python
# Get pending approvals
pending = engine.get_pending_approvals()

for approval in pending:
    print(f"Execution: {approval['execution_id']}")
    print(f"Rule: {approval['rule_name']}")
    print(f"Context: {approval['context']}")

# Approve
result = await engine.approve_execution(
    execution_id="exec-123",
    approver="admin@example.com",
)

# Or reject
result = await engine.reject_execution(
    execution_id="exec-123",
    rejector="admin@example.com",
    reason="False positive - no action needed",
)
```

### Auto-Approval

Automatically approve after a timeout:

```python
rule = RemediationRule(
    rule_id="auto-approve-rule",
    require_approval=True,
    auto_approve_after_seconds=300,  # Auto-approve after 5 minutes
    ...
)
```

## Safeguards

### Cooldown Period

Prevent rapid repeated executions:

```python
rule = RemediationRule(
    ...
    cooldown_seconds=900,  # 15 minutes between executions
)
```

### Rate Limiting

Limit executions per hour:

```python
rule = RemediationRule(
    ...
    max_executions_per_hour=4,  # Max 4 executions per hour
)
```

### Dry Run Mode

Test rules without execution:

```python
rule = RemediationRule(
    ...
    dry_run=True,  # Log actions but don't execute
)
```

### Action Retries

Configure retry behavior:

```python
action = RemediationAction(
    action_type="webhook",
    name="External API call",
    config={...},
    timeout_seconds=30,      # Action timeout
    retries=3,               # Number of retries
    retry_delay_seconds=10,  # Delay between retries
)
```

## API Endpoints

### Create Rule

```http
POST /api/v1/remediation/rules
Content-Type: application/json
Authorization: Bearer <token>

{
  "rule_id": "my-rule",
  "name": "My Remediation Rule",
  "trigger_type": "drift",
  "trigger_config": {
    "threshold": 0.3,
    "status": "critical"
  },
  "actions": [
    {
      "action_type": "update_reference",
      "name": "Update reference",
      "config": {"window_size": 10000}
    }
  ]
}
```

### Trigger Rule Manually

```http
POST /api/v1/remediation/rules/{rule_id}/trigger
Content-Type: application/json
Authorization: Bearer <token>

{
  "context": {
    "model_id": "my-model"
  },
  "force": true  // Bypass cooldown
}
```

### Get Execution History

```http
GET /api/v1/remediation/executions?rule_id=my-rule&limit=50
Authorization: Bearer <token>
```

### Approve/Reject Execution

```http
POST /api/v1/remediation/executions/{execution_id}/approve
Content-Type: application/json
Authorization: Bearer <token>

{
  "approver": "admin@example.com"
}
```

## Best Practices

### 1. Start with Notifications Only

Begin with notify-only rules to understand patterns:

```python
rule = RemediationRule(
    rule_id="drift-notification",
    name="Notify on Drift",
    trigger_type="drift",
    trigger_config={"threshold": 0.2},
    actions=[
        RemediationAction(
            action_type="notify",
            name="Alert team",
            config={
                "channels": ["slack-ml-alerts"],
                "message": "Drift detected: {drift_score} for {model_id}",
            },
        ),
    ],
)
```

### 2. Use Dry Run for Testing

Test rules before enabling:

```python
rule = RemediationRule(
    ...
    dry_run=True,  # Enable during testing
)
```

### 3. Set Appropriate Thresholds

Avoid alert fatigue with proper thresholds:

```python
# Good: Conservative thresholds with sustained check
trigger_config = {
    "threshold": 0.3,
    "sustained_minutes": 10,  # Must persist
}

# Bad: Too sensitive
trigger_config = {
    "threshold": 0.1,
}
```

### 4. Use Approval for Destructive Actions

Require approval for impactful actions:

```python
rule = RemediationRule(
    ...
    require_approval=any(
        a.action_type in ["rollback_model", "disable_model", "scale_deployment"]
        for a in actions
    ),
)
```

### 5. Monitor Remediation Metrics

Track remediation effectiveness:

```python
# Get rule statistics
stats = engine.get_rule_stats("my-rule")
print(f"Total executions: {stats['total_executions']}")
print(f"Success rate: {stats['success_rate']}")
print(f"Avg execution time: {stats['avg_duration_seconds']}s")
```

## Related Documentation

- [Alerting Setup](/docs/guides/alerting-setup) - Configure alert channels
- [Drift Detection](/docs/core-concepts/drift-detection) - Understand drift triggers
- [API Reference](/docs/api-reference/remediation) - Full API documentation

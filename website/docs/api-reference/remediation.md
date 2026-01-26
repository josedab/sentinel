# Remediation API Reference

The Remediation API provides endpoints for managing automated remediation rules, triggers, and executions.

## Rules

### Create Rule

Creates a new remediation rule.

```http
POST /api/v1/remediation/rules
Content-Type: application/json
Authorization: Bearer <token>
```

**Request Body:**

```json
{
  "rule_id": "auto-update-reference",
  "name": "Auto Update Reference on Drift",
  "description": "Automatically update reference data when drift exceeds threshold",
  "trigger_type": "drift",
  "trigger_config": {
    "threshold": 0.3,
    "status": ["warning", "critical"],
    "sustained_minutes": 5
  },
  "model_selector": {
    "matchLabels": {
      "environment": "production"
    }
  },
  "actions": [
    {
      "action_type": "update_reference",
      "name": "Update reference data",
      "config": {
        "window_size": 10000,
        "exclude_period_minutes": 60
      },
      "timeout_seconds": 300,
      "retries": 3
    }
  ],
  "require_approval": false,
  "cooldown_seconds": 900,
  "max_executions_per_hour": 4,
  "enabled": true,
  "notify_on_trigger": ["slack-ml-alerts"],
  "notify_on_success": ["slack-ml-alerts"],
  "notify_on_failure": ["pagerduty-ml"]
}
```

**Response:**

```json
{
  "rule_id": "auto-update-reference",
  "name": "Auto Update Reference on Drift",
  "created_at": "2024-01-15T10:30:00Z",
  "status": "active"
}
```

### Get Rule

Retrieves a specific rule.

```http
GET /api/v1/remediation/rules/{rule_id}
Authorization: Bearer <token>
```

**Response:**

```json
{
  "rule_id": "auto-update-reference",
  "name": "Auto Update Reference on Drift",
  "description": "...",
  "trigger_type": "drift",
  "trigger_config": {...},
  "actions": [...],
  "enabled": true,
  "created_at": "2024-01-15T10:30:00Z",
  "updated_at": "2024-01-15T10:30:00Z",
  "stats": {
    "total_executions": 15,
    "successful_executions": 14,
    "failed_executions": 1,
    "last_execution": "2024-01-20T08:15:00Z"
  }
}
```

### List Rules

Lists all remediation rules.

```http
GET /api/v1/remediation/rules
Authorization: Bearer <token>
```

**Query Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `enabled` | bool | Filter by enabled status |
| `trigger_type` | string | Filter by trigger type |
| `limit` | int | Maximum results (default: 50) |
| `offset` | int | Pagination offset |

**Response:**

```json
{
  "rules": [
    {
      "rule_id": "auto-update-reference",
      "name": "Auto Update Reference on Drift",
      "trigger_type": "drift",
      "enabled": true,
      "last_execution": "2024-01-20T08:15:00Z"
    }
  ],
  "total": 5,
  "limit": 50,
  "offset": 0
}
```

### Update Rule

Updates an existing rule.

```http
PATCH /api/v1/remediation/rules/{rule_id}
Content-Type: application/json
Authorization: Bearer <token>
```

**Request Body:**

```json
{
  "enabled": false,
  "trigger_config": {
    "threshold": 0.4
  },
  "cooldown_seconds": 1800
}
```

### Delete Rule

Deletes a remediation rule.

```http
DELETE /api/v1/remediation/rules/{rule_id}
Authorization: Bearer <token>
```

### Enable/Disable Rule

```http
POST /api/v1/remediation/rules/{rule_id}/enable
POST /api/v1/remediation/rules/{rule_id}/disable
Authorization: Bearer <token>
```

## Executions

### Trigger Rule

Manually triggers a remediation rule.

```http
POST /api/v1/remediation/rules/{rule_id}/trigger
Content-Type: application/json
Authorization: Bearer <token>
```

**Request Body:**

```json
{
  "context": {
    "model_id": "my-model",
    "drift_score": 0.35
  },
  "force": false
}
```

**Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `context` | object | Execution context |
| `force` | bool | Bypass cooldown and rate limits |

**Response:**

```json
{
  "execution_id": "exec-abc123",
  "rule_id": "auto-update-reference",
  "status": "executing",
  "started_at": "2024-01-20T10:00:00Z"
}
```

### Get Execution

Retrieves execution details.

```http
GET /api/v1/remediation/executions/{execution_id}
Authorization: Bearer <token>
```

**Response:**

```json
{
  "execution_id": "exec-abc123",
  "rule_id": "auto-update-reference",
  "status": "success",
  "started_at": "2024-01-20T10:00:00Z",
  "completed_at": "2024-01-20T10:00:15Z",
  "action_results": [
    {
      "action": "Update reference data",
      "success": true,
      "result": {
        "samples_used": 10000,
        "model_id": "my-model"
      },
      "attempts": 1
    }
  ],
  "metadata": {
    "context": {
      "model_id": "my-model",
      "drift_score": 0.35
    }
  }
}
```

### List Executions

Lists execution history.

```http
GET /api/v1/remediation/executions
Authorization: Bearer <token>
```

**Query Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `rule_id` | string | Filter by rule |
| `status` | string | Filter by status |
| `model_id` | string | Filter by model |
| `start_time` | datetime | Start of time range |
| `end_time` | datetime | End of time range |
| `limit` | int | Maximum results |
| `offset` | int | Pagination offset |

**Response:**

```json
{
  "executions": [
    {
      "execution_id": "exec-abc123",
      "rule_id": "auto-update-reference",
      "status": "success",
      "started_at": "2024-01-20T10:00:00Z",
      "completed_at": "2024-01-20T10:00:15Z"
    }
  ],
  "total": 150,
  "limit": 50,
  "offset": 0
}
```

## Approvals

### List Pending Approvals

Lists executions pending approval.

```http
GET /api/v1/remediation/approvals/pending
Authorization: Bearer <token>
```

**Response:**

```json
{
  "pending_approvals": [
    {
      "execution_id": "exec-xyz789",
      "rule_id": "high-risk-rollback",
      "rule_name": "High Risk Rollback",
      "requested_at": "2024-01-20T10:05:00Z",
      "context": {
        "model_id": "critical-model",
        "drift_score": 0.52
      },
      "approvers": ["ml-lead@example.com"],
      "expires_at": "2024-01-20T10:10:00Z"
    }
  ]
}
```

### Approve Execution

Approves a pending execution.

```http
POST /api/v1/remediation/executions/{execution_id}/approve
Content-Type: application/json
Authorization: Bearer <token>
```

**Request Body:**

```json
{
  "approver": "ml-lead@example.com",
  "comment": "Approved after review"
}
```

**Response:**

```json
{
  "execution_id": "exec-xyz789",
  "status": "executing",
  "approved_by": "ml-lead@example.com",
  "approved_at": "2024-01-20T10:06:00Z"
}
```

### Reject Execution

Rejects a pending execution.

```http
POST /api/v1/remediation/executions/{execution_id}/reject
Content-Type: application/json
Authorization: Bearer <token>
```

**Request Body:**

```json
{
  "rejector": "ml-lead@example.com",
  "reason": "False positive - manual investigation showed no actual drift"
}
```

**Response:**

```json
{
  "execution_id": "exec-xyz789",
  "status": "cancelled",
  "rejected_by": "ml-lead@example.com",
  "rejected_at": "2024-01-20T10:06:00Z",
  "reason": "False positive - manual investigation showed no actual drift"
}
```

## Actions

### List Available Actions

Lists available action types.

```http
GET /api/v1/remediation/actions
Authorization: Bearer <token>
```

**Response:**

```json
{
  "actions": [
    {
      "action_type": "update_reference",
      "name": "Update Reference Data",
      "description": "Updates the reference distribution for drift detection",
      "config_schema": {
        "window_size": {"type": "integer", "default": 10000},
        "source": {"type": "string", "enum": ["recent_predictions", "storage"]},
        "exclude_period_minutes": {"type": "integer", "default": 60}
      }
    },
    {
      "action_type": "rollback_model",
      "name": "Rollback Model",
      "description": "Rolls back to a previous model version"
    },
    {
      "action_type": "scale_deployment",
      "name": "Scale Deployment",
      "description": "Scales Kubernetes deployment"
    },
    {
      "action_type": "notify",
      "name": "Send Notification",
      "description": "Sends notifications to configured channels"
    },
    {
      "action_type": "webhook",
      "name": "Call Webhook",
      "description": "Calls external webhook"
    },
    {
      "action_type": "runbook",
      "name": "Execute Runbook",
      "description": "Executes a sequence of actions"
    },
    {
      "action_type": "disable_model",
      "name": "Disable Model",
      "description": "Temporarily disables model from serving"
    }
  ]
}
```

### Validate Action Config

Validates action configuration.

```http
POST /api/v1/remediation/actions/validate
Content-Type: application/json
Authorization: Bearer <token>
```

**Request Body:**

```json
{
  "action_type": "update_reference",
  "config": {
    "window_size": 50,
    "source": "recent_predictions"
  }
}
```

**Response:**

```json
{
  "valid": false,
  "errors": [
    "window_size must be at least 100"
  ]
}
```

## Triggers

### List Trigger Types

Lists available trigger types.

```http
GET /api/v1/remediation/triggers
Authorization: Bearer <token>
```

**Response:**

```json
{
  "triggers": [
    {
      "type": "drift",
      "name": "Drift Trigger",
      "description": "Triggers based on drift detection results",
      "config_schema": {
        "threshold": {"type": "number"},
        "status": {"type": "array", "items": {"type": "string"}},
        "sustained_minutes": {"type": "integer", "default": 0}
      }
    },
    {
      "type": "alert",
      "name": "Alert Trigger",
      "description": "Triggers based on alert conditions"
    },
    {
      "type": "metric",
      "name": "Metric Trigger",
      "description": "Triggers based on metric thresholds"
    },
    {
      "type": "composite",
      "name": "Composite Trigger",
      "description": "Combines multiple triggers with logical operators"
    },
    {
      "type": "schedule",
      "name": "Schedule Trigger",
      "description": "Time-based trigger using cron expressions"
    }
  ]
}
```

### Test Trigger

Tests a trigger configuration against current data.

```http
POST /api/v1/remediation/triggers/test
Content-Type: application/json
Authorization: Bearer <token>
```

**Request Body:**

```json
{
  "trigger_type": "drift",
  "trigger_config": {
    "threshold": 0.3,
    "status": ["critical"]
  },
  "model_id": "my-model"
}
```

**Response:**

```json
{
  "triggered": true,
  "reason": "Drift detected: score=0.35, status=critical",
  "context": {
    "model_id": "my-model",
    "drift_score": 0.35,
    "drift_status": "critical",
    "report_id": "report-123"
  },
  "evaluated_at": "2024-01-20T10:10:00Z"
}
```

## Statistics

### Get Rule Statistics

Gets execution statistics for a rule.

```http
GET /api/v1/remediation/rules/{rule_id}/stats
Authorization: Bearer <token>
```

**Query Parameters:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `period` | string | Time period (day, week, month) |

**Response:**

```json
{
  "rule_id": "auto-update-reference",
  "period": "week",
  "stats": {
    "total_executions": 28,
    "successful_executions": 26,
    "failed_executions": 2,
    "pending_approvals": 0,
    "success_rate": 0.93,
    "avg_duration_seconds": 12.5,
    "executions_by_day": {
      "2024-01-14": 4,
      "2024-01-15": 5,
      "2024-01-16": 3,
      "2024-01-17": 6,
      "2024-01-18": 4,
      "2024-01-19": 3,
      "2024-01-20": 3
    }
  }
}
```

### Get Engine Statistics

Gets overall remediation engine statistics.

```http
GET /api/v1/remediation/stats
Authorization: Bearer <token>
```

**Response:**

```json
{
  "total_rules": 12,
  "enabled_rules": 10,
  "total_executions_today": 45,
  "successful_executions_today": 43,
  "pending_approvals": 2,
  "rules_by_trigger_type": {
    "drift": 8,
    "alert": 3,
    "metric": 1
  },
  "executions_by_action_type": {
    "update_reference": 30,
    "notify": 45,
    "webhook": 12
  }
}
```

## Error Responses

### Standard Error Format

```json
{
  "error": {
    "code": "RULE_NOT_FOUND",
    "message": "Remediation rule not found: invalid-rule",
    "details": {
      "rule_id": "invalid-rule"
    }
  }
}
```

### Error Codes

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `RULE_NOT_FOUND` | 404 | Rule does not exist |
| `EXECUTION_NOT_FOUND` | 404 | Execution does not exist |
| `INVALID_RULE_CONFIG` | 400 | Rule configuration is invalid |
| `INVALID_TRIGGER_CONFIG` | 400 | Trigger configuration is invalid |
| `INVALID_ACTION_CONFIG` | 400 | Action configuration is invalid |
| `RULE_DISABLED` | 409 | Rule is disabled |
| `COOLDOWN_ACTIVE` | 429 | Rule is in cooldown period |
| `RATE_LIMITED` | 429 | Rule exceeded rate limit |
| `APPROVAL_NOT_FOUND` | 404 | No pending approval found |
| `APPROVAL_EXPIRED` | 410 | Approval request has expired |
| `UNAUTHORIZED_APPROVER` | 403 | User not authorized to approve |

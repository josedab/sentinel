---
sidebar_position: 5
title: Alerts
description: Alert management API endpoints.
---

# Alerts API

Endpoints for managing drift alerts.

## List Alerts

<span className="api-method api-method--get">GET</span> `/alerts`

List alerts with optional filtering.

### Query Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `model_id` | string | - | Filter by model |
| `severity` | string | - | Filter by severity (info, warning, critical) |
| `acknowledged` | boolean | - | Filter by acknowledgment status |
| `limit` | integer | 100 | Maximum results |
| `offset` | integer | 0 | Offset for pagination |
| `start_time` | string | - | Filter from this time |
| `end_time` | string | - | Filter until this time |

### Response

```json
{
  "items": [
    {
      "id": "alert-123",
      "model_id": "abc123",
      "severity": "critical",
      "title": "Critical drift detected in fraud-detector",
      "message": "Drift score 0.35 exceeds critical threshold 0.2",
      "acknowledged": false,
      "created_at": "2024-01-15T10:30:00Z",
      "details": {
        "overall_score": 0.35,
        "drifted_features": ["amount", "category"]
      }
    }
  ],
  "total": 15,
  "limit": 100,
  "offset": 0
}
```

### Examples

```bash
# All alerts
curl http://localhost:8000/alerts

# Unacknowledged critical alerts
curl "http://localhost:8000/alerts?severity=critical&acknowledged=false"

# Alerts for specific model
curl "http://localhost:8000/alerts?model_id=abc123"
```

---

## Get Alert Summary

<span className="api-method api-method--get">GET</span> `/alerts/summary`

Get summary of alert counts.

### Query Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `model_id` | string | - | Filter by model |

### Response

```json
{
  "total": 25,
  "unacknowledged": 5,
  "by_severity": {
    "critical": 3,
    "warning": 12,
    "info": 10
  },
  "by_model": {
    "abc123": 15,
    "def456": 10
  },
  "recent_24h": 8
}
```

### Example

```bash
curl http://localhost:8000/alerts/summary
```

---

## Get Alert

<span className="api-method api-method--get">GET</span> `/alerts/{alert_id}`

Get a specific alert by ID.

### Path Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `alert_id` | string | Alert ID |

### Response

```json
{
  "id": "alert-123",
  "model_id": "abc123",
  "severity": "critical",
  "title": "Critical drift detected in fraud-detector",
  "message": "Drift score 0.35 exceeds critical threshold 0.2",
  "acknowledged": false,
  "acknowledged_by": null,
  "acknowledged_at": null,
  "note": null,
  "created_at": "2024-01-15T10:30:00Z",
  "details": {
    "overall_score": 0.35,
    "overall_status": "critical",
    "drifted_features": ["amount", "category"],
    "drift_report_id": "report-456"
  }
}
```

### Example

```bash
curl http://localhost:8000/alerts/alert-123
```

---

## Acknowledge Alert

<span className="api-method api-method--post">POST</span> `/alerts/{alert_id}/acknowledge`

Acknowledge an alert.

### Path Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `alert_id` | string | Alert ID |

### Request Body

```json
{
  "acknowledged_by": "user@example.com",
  "note": "Investigated - expected seasonal drift"
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `acknowledged_by` | string | No | Who acknowledged |
| `note` | string | No | Acknowledgment note |

### Response

```json
{
  "id": "alert-123",
  "acknowledged": true,
  "acknowledged_by": "user@example.com",
  "acknowledged_at": "2024-01-15T11:00:00Z",
  "note": "Investigated - expected seasonal drift"
}
```

### Example

```bash
curl -X POST http://localhost:8000/alerts/alert-123/acknowledge \
  -H "Content-Type: application/json" \
  -d '{
    "acknowledged_by": "user@example.com",
    "note": "Seasonal drift, expected"
  }'
```

---

## Alert Severity Levels

| Severity | Description | Typical Action |
|----------|-------------|----------------|
| `info` | Informational | Log only |
| `warning` | Warning level drift | Investigate |
| `critical` | Critical drift | Immediate action |

---

## Webhook Alert Payload

When alerts are sent to webhooks, the payload format is:

```json
{
  "alert_id": "alert-123",
  "model_id": "abc123",
  "model_name": "fraud-detector",
  "model_version": "1.0.0",
  "severity": "critical",
  "title": "Critical drift detected in fraud-detector",
  "message": "Drift score 0.35 exceeds critical threshold 0.2",
  "timestamp": "2024-01-15T10:30:00Z",
  "drift_report": {
    "overall_status": "critical",
    "overall_score": 0.35,
    "feature_results": [
      {
        "feature_name": "amount",
        "drift_score": 0.42,
        "status": "critical"
      }
    ]
  },
  "dashboard_url": "https://sentinel.example.com/models/abc123"
}
```

---

## Best Practices

### Alert Routing

Use severity to route alerts:

```python
if alert.severity == "critical":
    # Page on-call
    send_to_pagerduty(alert)
elif alert.severity == "warning":
    # Notify team
    send_to_slack(alert)
```

### Acknowledgment Notes

Include useful information:

```json
{
  "acknowledged_by": "jane@example.com",
  "note": "Seasonal drift due to holiday shopping. Model v1.1 trained on recent data deployed. Monitoring."
}
```

---
sidebar_position: 4
title: Drift
description: Drift detection API endpoints.
---

# Drift API

Endpoints for monitoring and analyzing data drift.

## Get Drift Status

<span className="api-method api-method--get">GET</span> `/drift/{model_id}/status`

Get the current drift status for a model.

### Path Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `model_id` | string | Model ID |

### Response

```json
{
  "model_id": "abc123",
  "overall_status": "warning",
  "overall_score": 0.1523,
  "feature_status": {
    "amount": {
      "status": "warning",
      "score": 0.1842
    },
    "category": {
      "status": "no_drift",
      "score": 0.0521
    }
  },
  "last_check": "2024-01-15T10:30:00Z",
  "sample_count": 1500
}
```

### Status Values

| Status | Description |
|--------|-------------|
| `no_drift` | Score below warning threshold |
| `warning` | Score between warning and critical |
| `critical` | Score above critical threshold |
| `unknown` | Insufficient data or no reference |

### Example

```bash
curl http://localhost:8000/drift/abc123/status
```

---

## Trigger Drift Check

<span className="api-method api-method--post">POST</span> `/drift/{model_id}/check`

Manually trigger a drift analysis.

### Path Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `model_id` | string | Model ID |

### Query Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `method` | string | auto | Detection method |
| `window` | string | 24h | Time window for current data |

### Response

```json
{
  "model_id": "abc123",
  "timestamp": "2024-01-15T10:30:00Z",
  "overall_status": "warning",
  "overall_score": 0.1523,
  "feature_results": [
    {
      "feature_name": "amount",
      "drift_score": 0.1842,
      "drift_detected": true,
      "status": "warning",
      "method": "ks_test",
      "p_value": 0.032,
      "details": {
        "reference_mean": 150.0,
        "current_mean": 185.0,
        "reference_std": 75.0,
        "current_std": 82.0
      }
    },
    {
      "feature_name": "category",
      "drift_score": 0.0521,
      "drift_detected": false,
      "status": "no_drift",
      "method": "chi_square",
      "p_value": 0.412
    }
  ],
  "sample_count": {
    "reference": 1000,
    "current": 500
  }
}
```

### Example

```bash
# Default check
curl -X POST http://localhost:8000/drift/abc123/check

# With specific method
curl -X POST "http://localhost:8000/drift/abc123/check?method=psi"

# With custom window
curl -X POST "http://localhost:8000/drift/abc123/check?window=7d"
```

---

## Get Drift History

<span className="api-method api-method--get">GET</span> `/drift/{model_id}/history`

Get historical drift reports.

### Path Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `model_id` | string | Model ID |

### Query Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `limit` | integer | 100 | Maximum results |
| `offset` | integer | 0 | Offset for pagination |
| `start_time` | string | - | Filter from this time |
| `end_time` | string | - | Filter until this time |

### Response

```json
{
  "items": [
    {
      "id": "report-123",
      "model_id": "abc123",
      "timestamp": "2024-01-15T10:30:00Z",
      "overall_status": "warning",
      "overall_score": 0.1523,
      "feature_results": [...]
    },
    {
      "id": "report-122",
      "model_id": "abc123",
      "timestamp": "2024-01-15T10:00:00Z",
      "overall_status": "no_drift",
      "overall_score": 0.0823,
      "feature_results": [...]
    }
  ],
  "total": 50,
  "limit": 100,
  "offset": 0
}
```

### Example

```bash
# Recent history
curl "http://localhost:8000/drift/abc123/history?limit=10"

# History for date range
curl "http://localhost:8000/drift/abc123/history?start_time=2024-01-01T00:00:00Z&end_time=2024-01-15T00:00:00Z"
```

---

## Detection Methods

### Available Methods

| Method | Best For | Description |
|--------|----------|-------------|
| `auto` | Any | Automatic selection based on data type |
| `ks_test` | Numeric | Kolmogorov-Smirnov test |
| `psi` | Both | Population Stability Index |
| `js_divergence` | Both | Jensen-Shannon Divergence |
| `chi_square` | Categorical | Chi-Square test |

### Method Selection

When `method=auto`:
- **Numeric features**: Uses `ks_test`
- **Categorical features**: Uses `chi_square`

Override per request:

```bash
curl -X POST "http://localhost:8000/drift/abc123/check?method=psi"
```

---

## Error Responses

### 404 - Reference Data Not Found

```json
{
  "detail": "Reference data not set for model abc123",
  "status_code": 404
}
```

Set reference data before checking drift.

### 400 - Insufficient Data

```json
{
  "detail": "Insufficient samples for drift detection. Required: 100, Available: 50",
  "status_code": 400
}
```

Log more predictions before checking drift.

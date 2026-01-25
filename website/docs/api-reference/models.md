---
sidebar_position: 2
title: Models
description: Model management API endpoints.
---

# Models API

Endpoints for managing ML models in Sentinel.

## List Models

<span className="api-method api-method--get">GET</span> `/models`

List all registered models.

### Query Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `limit` | integer | 100 | Maximum results |
| `offset` | integer | 0 | Offset for pagination |

### Response

```json
{
  "items": [
    {
      "id": "abc123",
      "name": "fraud-detector",
      "version": "1.0.0",
      "prediction_type": "classification",
      "description": "Fraud detection model",
      "features": [
        {"name": "amount", "data_type": "numeric"},
        {"name": "category", "data_type": "categorical"}
      ],
      "created_at": "2024-01-15T10:30:00Z",
      "updated_at": "2024-01-15T10:30:00Z"
    }
  ],
  "total": 1,
  "limit": 100,
  "offset": 0
}
```

### Example

```bash
curl http://localhost:8000/models
```

---

## Register Model

<span className="api-method api-method--post">POST</span> `/models`

Register a new model.

### Request Body

```json
{
  "name": "fraud-detector",
  "version": "1.0.0",
  "prediction_type": "classification",
  "description": "Credit card fraud detection model",
  "features": [
    {"name": "amount", "data_type": "numeric"},
    {"name": "merchant_category", "data_type": "categorical"},
    {"name": "hour", "data_type": "numeric"}
  ]
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `name` | string | Yes | Model name |
| `version` | string | No | Model version |
| `prediction_type` | string | No | "classification" or "regression" |
| `description` | string | No | Model description |
| `features` | array | Yes | Feature definitions |

### Response

```json
{
  "id": "abc123",
  "name": "fraud-detector",
  "version": "1.0.0",
  "prediction_type": "classification",
  "description": "Credit card fraud detection model",
  "features": [...],
  "created_at": "2024-01-15T10:30:00Z"
}
```

### Example

```bash
curl -X POST http://localhost:8000/models \
  -H "Content-Type: application/json" \
  -d '{
    "name": "fraud-detector",
    "version": "1.0.0",
    "features": [
      {"name": "amount", "data_type": "numeric"}
    ]
  }'
```

---

## Get Model

<span className="api-method api-method--get">GET</span> `/models/{model_id}`

Get a specific model by ID.

### Path Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `model_id` | string | Model ID |

### Response

```json
{
  "id": "abc123",
  "name": "fraud-detector",
  "version": "1.0.0",
  "prediction_type": "classification",
  "features": [...],
  "alert_on_warning": true,
  "alert_on_critical": true,
  "created_at": "2024-01-15T10:30:00Z",
  "updated_at": "2024-01-15T10:30:00Z"
}
```

### Example

```bash
curl http://localhost:8000/models/abc123
```

---

## Update Model

<span className="api-method api-method--patch">PATCH</span> `/models/{model_id}`

Update model properties.

### Path Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `model_id` | string | Model ID |

### Request Body

```json
{
  "description": "Updated description",
  "alert_on_warning": true,
  "alert_on_critical": true
}
```

All fields are optional.

### Response

Returns the updated model.

### Example

```bash
curl -X PATCH http://localhost:8000/models/abc123 \
  -H "Content-Type: application/json" \
  -d '{"alert_on_warning": true}'
```

---

## Delete Model

<span className="api-method api-method--delete">DELETE</span> `/models/{model_id}`

Delete a model and all associated data.

### Path Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `model_id` | string | Model ID |

### Response

`204 No Content`

### Example

```bash
curl -X DELETE http://localhost:8000/models/abc123
```

---

## Get Reference Data

<span className="api-method api-method--get">GET</span> `/models/{model_id}/reference`

Get reference data for a model.

### Response

```json
{
  "model_id": "abc123",
  "n_samples": 1000,
  "feature_statistics": {
    "amount": {
      "mean": 150.0,
      "std": 75.0,
      "min": 0.0,
      "max": 10000.0
    },
    "category": {
      "categories": ["A", "B", "C"],
      "counts": [400, 350, 250]
    }
  },
  "created_at": "2024-01-15T10:30:00Z"
}
```

### Example

```bash
curl http://localhost:8000/models/abc123/reference
```

---

## Set Reference Data

<span className="api-method api-method--post">POST</span> `/models/{model_id}/reference`

Set or update reference data.

### Request Body

```json
{
  "n_samples": 1000,
  "feature_statistics": {
    "amount": {
      "mean": 150.0,
      "std": 75.0,
      "min": 0.0,
      "max": 10000.0
    },
    "category": {
      "categories": ["A", "B", "C"],
      "counts": [400, 350, 250]
    }
  }
}
```

### Response

```json
{
  "model_id": "abc123",
  "n_samples": 1000,
  "feature_statistics": {...},
  "created_at": "2024-01-15T10:30:00Z"
}
```

### Example

```bash
curl -X POST http://localhost:8000/models/abc123/reference \
  -H "Content-Type: application/json" \
  -d '{
    "n_samples": 1000,
    "feature_statistics": {
      "amount": {"mean": 150.0, "std": 75.0}
    }
  }'
```

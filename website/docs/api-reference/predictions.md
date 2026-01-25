---
sidebar_position: 3
title: Predictions
description: Prediction logging API endpoints.
---

# Predictions API

Endpoints for logging and querying predictions.

## Log Prediction

<span className="api-method api-method--post">POST</span> `/predictions`

Log a single prediction.

### Request Body

```json
{
  "model_id": "abc123",
  "features": {
    "amount": 150.0,
    "merchant_category": "retail",
    "hour": 14
  },
  "prediction": 1,
  "prediction_proba": [0.3, 0.7],
  "metadata": {
    "request_id": "req-456",
    "user_id": "user-789"
  }
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `model_id` | string | Yes | Model ID |
| `features` | object | Yes | Feature values |
| `prediction` | any | Yes | Model prediction |
| `prediction_proba` | array | No | Class probabilities |
| `metadata` | object | No | Additional metadata |
| `timestamp` | string | No | ISO 8601 timestamp (defaults to now) |

### Response

```json
{
  "id": "pred-abc123",
  "model_id": "abc123",
  "features": {...},
  "prediction": 1,
  "prediction_proba": [0.3, 0.7],
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### Example

```bash
curl -X POST http://localhost:8000/predictions \
  -H "Content-Type: application/json" \
  -d '{
    "model_id": "abc123",
    "features": {"amount": 150.0, "category": "retail"},
    "prediction": 1
  }'
```

---

## Log Batch Predictions

<span className="api-method api-method--post">POST</span> `/predictions/batch`

Log multiple predictions in a single request.

### Request Body

```json
{
  "model_id": "abc123",
  "predictions": [
    {
      "features": {"amount": 100.0, "category": "food"},
      "prediction": 0,
      "prediction_proba": [0.8, 0.2]
    },
    {
      "features": {"amount": 500.0, "category": "travel"},
      "prediction": 1,
      "prediction_proba": [0.3, 0.7]
    }
  ]
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `model_id` | string | Yes | Model ID |
| `predictions` | array | Yes | Array of predictions (max 1000) |

### Response

```json
{
  "count": 2,
  "model_id": "abc123",
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### Example

```bash
curl -X POST http://localhost:8000/predictions/batch \
  -H "Content-Type: application/json" \
  -d '{
    "model_id": "abc123",
    "predictions": [
      {"features": {"amount": 100.0}, "prediction": 0},
      {"features": {"amount": 500.0}, "prediction": 1}
    ]
  }'
```

---

## List Predictions

<span className="api-method api-method--get">GET</span> `/predictions`

Query logged predictions.

### Query Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `model_id` | string | - | Filter by model ID |
| `limit` | integer | 100 | Maximum results (max 1000) |
| `offset` | integer | 0 | Offset for pagination |
| `start_time` | string | - | ISO 8601 start time |
| `end_time` | string | - | ISO 8601 end time |

### Response

```json
{
  "items": [
    {
      "id": "pred-abc123",
      "model_id": "abc123",
      "features": {
        "amount": 150.0,
        "category": "retail"
      },
      "prediction": 1,
      "prediction_proba": [0.3, 0.7],
      "timestamp": "2024-01-15T10:30:00Z"
    }
  ],
  "total": 1000,
  "limit": 100,
  "offset": 0
}
```

### Example

```bash
# Get recent predictions for a model
curl "http://localhost:8000/predictions?model_id=abc123&limit=50"

# Get predictions in time range
curl "http://localhost:8000/predictions?model_id=abc123&start_time=2024-01-15T00:00:00Z"
```

---

## Best Practices

### Batch Logging

For high-volume systems, use batch logging:

```python
# Collect predictions
batch = []
for request in requests:
    result = model.predict(request)
    batch.append({"features": request, "prediction": result})

    if len(batch) >= 100:
        requests.post("/predictions/batch", json={
            "model_id": model_id,
            "predictions": batch
        })
        batch = []
```

### Include Metadata

Add request context for debugging:

```json
{
  "model_id": "abc123",
  "features": {...},
  "prediction": 1,
  "metadata": {
    "request_id": "req-123",
    "user_id": "user-456",
    "session_id": "sess-789",
    "version": "1.0.0"
  }
}
```

### Timestamp Override

For batch processing or replay:

```json
{
  "model_id": "abc123",
  "features": {...},
  "prediction": 1,
  "timestamp": "2024-01-14T10:30:00Z"
}
```

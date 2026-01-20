# REST API Reference

Sentinel provides a FastAPI-based REST API for all operations.

## Base URL

```
http://localhost:8000
```

## Authentication

If an API key is configured, include it in the header:

```
X-API-Key: your-api-key
```

## Endpoints

### Health

#### GET /health

Check API health status.

**Response:**
```json
{
  "status": "healthy",
  "version": "0.1.0",
  "timestamp": "2024-01-15T10:30:00Z"
}
```

#### GET /ready

Check readiness with component status.

**Response:**
```json
{
  "status": "ready",
  "version": "0.1.0",
  "timestamp": "2024-01-15T10:30:00Z",
  "components": {
    "storage": "healthy",
    "scheduler": "running"
  }
}
```

### Models

#### GET /models

List all registered models.

**Query Parameters:**
- `page` (int, default: 1): Page number
- `page_size` (int, default: 50): Items per page

**Response:**
```json
{
  "items": [
    {
      "id": "uuid",
      "name": "my-model",
      "version": "1.0.0",
      "features": [...],
      "created_at": "2024-01-15T10:30:00Z"
    }
  ],
  "total": 5,
  "page": 1,
  "page_size": 50,
  "has_more": false
}
```

#### POST /models

Register a new model.

**Request Body:**
```json
{
  "name": "fraud-detector",
  "version": "2.1.0",
  "description": "Fraud detection model",
  "features": [
    {"name": "amount", "data_type": "numeric", "importance": 0.9},
    {"name": "category", "data_type": "categorical"}
  ],
  "prediction_type": "classification",
  "drift_check_interval_minutes": 60,
  "min_samples_for_drift": 100,
  "warning_threshold": 0.1,
  "critical_threshold": 0.2
}
```

**Response:** Created ModelConfig object

#### GET /models/{model_id}

Get a specific model.

#### PATCH /models/{model_id}

Update model configuration.

#### DELETE /models/{model_id}

Delete a model and its data.

### Reference Data

#### POST /models/{model_id}/reference

Set reference data for a model.

**Request Body:**
```json
{
  "feature_statistics": {
    "amount": {"mean": 150.0, "std": 200.0, "min": 0.01, "max": 10000.0},
    "category": {"categories": ["A", "B", "C"], "counts": [400, 350, 250]}
  },
  "n_samples": 10000,
  "prediction_statistics": {
    "classes": [0, 1],
    "counts": [8000, 2000]
  }
}
```

#### GET /models/{model_id}/reference

Get current reference data.

### Predictions

#### POST /predictions

Log a single prediction.

**Request Body:**
```json
{
  "model_id": "uuid",
  "features": {"amount": 125.50, "category": "A"},
  "prediction": 0,
  "prediction_proba": [0.95, 0.05],
  "timestamp": "2024-01-15T10:30:00Z",
  "metadata": {"request_id": "abc123"}
}
```

**Response:**
```json
{
  "id": "prediction-uuid"
}
```

#### POST /predictions/batch

Log multiple predictions.

**Request Body:**
```json
{
  "predictions": [
    {"model_id": "uuid", "features": {...}, "prediction": 0},
    {"model_id": "uuid", "features": {...}, "prediction": 1}
  ]
}
```

**Response:**
```json
{
  "count": 2
}
```

#### GET /predictions

Query predictions.

**Query Parameters:**
- `model_id` (required): Model identifier
- `start_time`: Start of time range (ISO 8601)
- `end_time`: End of time range (ISO 8601)
- `page`, `page_size`: Pagination

### Drift

#### GET /drift/{model_id}/status

Get current drift status.

**Response:**
```json
{
  "model_id": "uuid",
  "status": "warning",
  "overall_score": 0.15,
  "last_check_time": "2024-01-15T10:00:00Z",
  "feature_status": {
    "amount": {"status": "no_drift", "score": 0.05},
    "category": {"status": "warning", "score": 0.18}
  }
}
```

#### POST /drift/{model_id}/check

Trigger a drift check.

**Request Body (optional):**
```json
{
  "start_time": "2024-01-14T10:00:00Z",
  "end_time": "2024-01-15T10:00:00Z"
}
```

**Response:** DriftReport object

#### GET /drift/{model_id}/history

Get drift report history.

**Query Parameters:**
- `page`, `page_size`: Pagination

### Alerts

#### GET /alerts

List alerts.

**Query Parameters:**
- `model_id`: Filter by model
- `acknowledged`: Filter by acknowledgment status (true/false)
- `page`, `page_size`: Pagination

#### POST /alerts/{alert_id}/acknowledge

Acknowledge an alert.

**Request Body:**
```json
{
  "acknowledged_by": "operator@example.com"
}
```

## Error Responses

All errors follow this format:

```json
{
  "detail": "Error message describing what went wrong"
}
```

**Common Status Codes:**
- `400` - Bad Request (invalid input)
- `401` - Unauthorized (missing/invalid API key)
- `404` - Not Found
- `422` - Validation Error
- `500` - Internal Server Error

## OpenAPI Documentation

Interactive API documentation is available at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

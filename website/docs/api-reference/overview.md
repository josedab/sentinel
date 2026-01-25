---
sidebar_position: 1
title: Overview
description: REST API overview and authentication.
---

# API Overview

Sentinel provides a REST API for all operations. The API follows REST conventions and returns JSON responses.

## Base URL

```
http://localhost:8000
```

Production deployments should use HTTPS.

## Authentication

If API key authentication is enabled, include the key in the `X-API-Key` header:

```bash
curl -H "X-API-Key: your-api-key" http://localhost:8000/models
```

## Response Format

All responses are JSON:

```json
{
  "id": "abc123",
  "name": "my-model",
  "created_at": "2024-01-15T10:30:00Z"
}
```

### List Responses

List endpoints return paginated results:

```json
{
  "items": [...],
  "total": 100,
  "limit": 10,
  "offset": 0
}
```

### Error Responses

```json
{
  "detail": "Model not found",
  "status_code": 404
}
```

## Common Headers

| Header | Description |
|--------|-------------|
| `X-API-Key` | API key (if authentication enabled) |
| `Content-Type` | `application/json` for request bodies |

## HTTP Status Codes

| Code | Meaning |
|------|---------|
| 200 | Success |
| 201 | Created |
| 204 | No Content (successful delete) |
| 400 | Bad Request (validation error) |
| 401 | Unauthorized (invalid API key) |
| 404 | Not Found |
| 409 | Conflict (resource already exists) |
| 500 | Internal Server Error |

## Endpoints Summary

### Health

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| GET | `/ready` | Readiness check |

### Models

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/models` | List models |
| POST | `/models` | Register model |
| GET | `/models/{id}` | Get model |
| PATCH | `/models/{id}` | Update model |
| DELETE | `/models/{id}` | Delete model |
| GET | `/models/{id}/reference` | Get reference data |
| POST | `/models/{id}/reference` | Set reference data |

### Predictions

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/predictions` | List predictions |
| POST | `/predictions` | Log prediction |
| POST | `/predictions/batch` | Log batch predictions |

### Drift

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/drift/{model_id}/status` | Get drift status |
| POST | `/drift/{model_id}/check` | Trigger drift check |
| GET | `/drift/{model_id}/history` | Get drift history |

### Alerts

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/alerts` | List alerts |
| GET | `/alerts/summary` | Get alert summary |
| POST | `/alerts/{id}/acknowledge` | Acknowledge alert |

### Metrics

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/metrics` | Prometheus metrics |

## OpenAPI Documentation

Interactive API documentation is available at:
- Swagger UI: `/docs`
- ReDoc: `/redoc`
- OpenAPI JSON: `/openapi.json`

## Rate Limiting

Default rate limits (configurable):

| Endpoint | Limit |
|----------|-------|
| `/predictions` | 1000/min |
| `/predictions/batch` | 100/min |
| Other endpoints | 100/min |

## Versioning

The API is currently at v1. Version is included in responses:

```json
{
  "version": "0.1.0",
  "api_version": "v1"
}
```

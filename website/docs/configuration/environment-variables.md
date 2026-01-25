---
sidebar_position: 1
title: Environment Variables
description: All environment variables for configuring Sentinel.
---

# Environment Variables

Sentinel is configured via environment variables with the `SENTINEL_` prefix.

## API Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `SENTINEL_API_HOST` | `127.0.0.1` | API server host |
| `SENTINEL_API_PORT` | `8000` | API server port |
| `SENTINEL_API_KEY` | - | API key for authentication |
| `SENTINEL_API_WORKERS` | `1` | Number of uvicorn workers |
| `SENTINEL_API_RELOAD` | `false` | Enable auto-reload (dev only) |

### CORS

| Variable | Default | Description |
|----------|---------|-------------|
| `SENTINEL_CORS_ORIGINS` | `["*"]` | Allowed CORS origins (JSON array) |

## Storage

| Variable | Default | Description |
|----------|---------|-------------|
| `SENTINEL_STORAGE_TYPE` | `sqlite` | Storage backend (sqlite, postgresql) |
| `SENTINEL_STORAGE_SQLITE_PATH` | `sentinel.db` | SQLite database path |
| `SENTINEL_STORAGE_SQLITE_WAL_MODE` | `true` | Enable WAL mode |
| `SENTINEL_DATABASE_URL` | - | PostgreSQL connection URL |

## Drift Detection

| Variable | Default | Description |
|----------|---------|-------------|
| `SENTINEL_DRIFT_WARNING_THRESHOLD` | `0.1` | Warning threshold |
| `SENTINEL_DRIFT_CRITICAL_THRESHOLD` | `0.2` | Critical threshold |
| `SENTINEL_DRIFT_DEFAULT_METHOD` | `auto` | Default detection method |
| `SENTINEL_DRIFT_MIN_SAMPLES` | `100` | Minimum samples for detection |
| `SENTINEL_DRIFT_CHECK_INTERVAL` | `300` | Auto-check interval (seconds) |

## Metrics

| Variable | Default | Description |
|----------|---------|-------------|
| `SENTINEL_METRICS_ENABLED` | `false` | Enable Prometheus metrics |
| `SENTINEL_METRICS_COLLECT_INTERVAL` | `30` | Metrics collection interval |

## Alerting

### General

| Variable | Default | Description |
|----------|---------|-------------|
| `SENTINEL_ALERT_COOLDOWN_MINUTES` | `60` | Min time between same alerts |

### Slack

| Variable | Default | Description |
|----------|---------|-------------|
| `SENTINEL_SLACK_WEBHOOK_URL` | - | Slack webhook URL |
| `SENTINEL_SLACK_CHANNEL` | - | Override default channel |

### PagerDuty

| Variable | Default | Description |
|----------|---------|-------------|
| `SENTINEL_PAGERDUTY_ROUTING_KEY` | - | PagerDuty routing key |

### Email

| Variable | Default | Description |
|----------|---------|-------------|
| `SENTINEL_SMTP_HOST` | - | SMTP server host |
| `SENTINEL_SMTP_PORT` | `587` | SMTP server port |
| `SENTINEL_SMTP_USER` | - | SMTP username |
| `SENTINEL_SMTP_PASSWORD` | - | SMTP password |
| `SENTINEL_ALERT_EMAILS` | - | Recipient emails (comma-separated) |

## Logging

| Variable | Default | Description |
|----------|---------|-------------|
| `SENTINEL_LOG_LEVEL` | `INFO` | Log level (DEBUG, INFO, WARNING, ERROR) |
| `SENTINEL_LOG_FORMAT` | `text` | Log format (text, json) |
| `SENTINEL_DEBUG` | `false` | Enable debug mode |

## Dashboard

| Variable | Default | Description |
|----------|---------|-------------|
| `SENTINEL_DASHBOARD_API_URL` | `http://localhost:8000` | API URL for dashboard |

## Example .env File

```bash
# .env
# API
SENTINEL_API_HOST=0.0.0.0
SENTINEL_API_PORT=8000
SENTINEL_API_KEY=your-secure-api-key

# Storage
SENTINEL_STORAGE_TYPE=sqlite
SENTINEL_STORAGE_SQLITE_PATH=/data/sentinel.db

# Drift
SENTINEL_DRIFT_WARNING_THRESHOLD=0.1
SENTINEL_DRIFT_CRITICAL_THRESHOLD=0.2

# Metrics
SENTINEL_METRICS_ENABLED=true

# Alerting
SENTINEL_SLACK_WEBHOOK_URL=https://hooks.slack.com/services/T00/B00/xxx
SENTINEL_ALERT_COOLDOWN_MINUTES=60

# Logging
SENTINEL_LOG_LEVEL=INFO
SENTINEL_LOG_FORMAT=json
```

## Docker Compose Example

```yaml
services:
  sentinel:
    image: ghcr.io/sentinel-ml/sentinel:latest
    environment:
      - SENTINEL_API_HOST=0.0.0.0
      - SENTINEL_API_KEY=${SENTINEL_API_KEY}
      - SENTINEL_METRICS_ENABLED=true
    env_file:
      - .env
```

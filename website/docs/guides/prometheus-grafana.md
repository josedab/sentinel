---
sidebar_position: 4
title: Prometheus & Grafana
description: Set up Prometheus metrics and Grafana dashboards for Sentinel.
---

# Prometheus & Grafana Integration

Sentinel exposes Prometheus metrics for integration with your existing monitoring infrastructure.

## Installation

```bash
pip install sentinel-ml[metrics]
```

## Enable Metrics

Set the environment variable:

```bash
export SENTINEL_METRICS_ENABLED=true
sentinel-api
```

Or configure in code:

```python
from sentinel.core.config import set_config, SentinelConfig, MetricsConfig

config = SentinelConfig(
    metrics=MetricsConfig(
        enabled=True,
        collect_interval_seconds=30,
    )
)
set_config(config)
```

## Available Metrics

Access metrics at `http://localhost:8000/metrics`.

### Model Metrics

| Metric | Type | Labels | Description |
|--------|------|--------|-------------|
| `sentinel_predictions_total` | Counter | model_id, model_name | Total predictions logged |
| `sentinel_drift_score` | Gauge | model_id, model_name, feature | Current drift score |
| `sentinel_drift_status` | Gauge | model_id, model_name | Drift status (0=ok, 1=warning, 2=critical) |
| `sentinel_models_total` | Gauge | - | Total registered models |

### Alert Metrics

| Metric | Type | Labels | Description |
|--------|------|--------|-------------|
| `sentinel_alerts_total` | Gauge | model_id, severity, acknowledged | Total alerts |
| `sentinel_alerts_unacknowledged` | Gauge | model_id, severity | Unacknowledged alerts |

### API Metrics

| Metric | Type | Labels | Description |
|--------|------|--------|-------------|
| `sentinel_api_requests_total` | Counter | endpoint, method, status | API requests |
| `sentinel_api_request_duration_seconds` | Histogram | endpoint, method | Request latency |

## Prometheus Configuration

Add Sentinel to your `prometheus.yml`:

```yaml
scrape_configs:
  - job_name: 'sentinel'
    static_configs:
      - targets: ['localhost:8000']
    scrape_interval: 30s
    metrics_path: /metrics
```

### With Service Discovery

```yaml
scrape_configs:
  - job_name: 'sentinel'
    kubernetes_sd_configs:
      - role: pod
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_label_app]
        regex: sentinel
        action: keep
      - source_labels: [__meta_kubernetes_pod_container_port_number]
        regex: "8000"
        action: keep
```

## Docker Compose Setup

Use the monitoring profile:

```bash
docker-compose --profile monitoring up
```

This includes:
- Prometheus (http://localhost:9090)
- Grafana (http://localhost:3000)
- Pre-configured datasource and dashboards

### Manual Setup

```yaml
# docker-compose.monitoring.yml
version: '3.8'

services:
  prometheus:
    image: prom/prometheus:latest
    ports:
      - "9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml

  grafana:
    image: grafana/grafana:latest
    ports:
      - "3000:3000"
    environment:
      - GF_SECURITY_ADMIN_PASSWORD=admin
    volumes:
      - ./grafana/provisioning:/etc/grafana/provisioning
```

## Grafana Dashboard

### Import Pre-built Dashboard

1. Open Grafana (http://localhost:3000)
2. Go to **Dashboards** → **Import**
3. Upload `deploy/docker/grafana/provisioning/dashboards/sentinel-overview.json`

### Dashboard Panels

The pre-built dashboard includes:

#### Overview Row
- **Models Count**: Total registered models
- **Predictions (24h)**: Predictions in last 24 hours
- **Active Alerts**: Unacknowledged alerts
- **Drift Status**: Current drift status distribution

#### Drift Monitoring Row
- **Drift Score by Model**: Time series of drift scores
- **Drift Score by Feature**: Feature-level drift breakdown
- **Drift Status Timeline**: Status changes over time

#### Alerts Row
- **Alert Count by Severity**: Pie chart of alert distribution
- **Alert Timeline**: Alert events over time
- **Unacknowledged Alerts**: Table of active alerts

#### API Performance Row
- **Request Rate**: Requests per second
- **Request Latency**: P50, P95, P99 latencies
- **Error Rate**: 4xx and 5xx responses

### Custom Queries

```promql
# Drift score for specific model
sentinel_drift_score{model_name="fraud-detector"}

# Prediction rate (per minute)
rate(sentinel_predictions_total[5m]) * 60

# Average drift score across all features
avg(sentinel_drift_score) by (model_name)

# Models with critical drift
count(sentinel_drift_status == 2) by (model_name)

# API error rate
sum(rate(sentinel_api_requests_total{status=~"5.."}[5m]))
  / sum(rate(sentinel_api_requests_total[5m])) * 100

# P95 latency by endpoint
histogram_quantile(0.95,
  rate(sentinel_api_request_duration_seconds_bucket[5m])
) by (endpoint)
```

## Alerting with Prometheus

### Prometheus Alerting Rules

Create `alerts.yml`:

```yaml
groups:
  - name: sentinel
    rules:
      - alert: ModelDriftCritical
        expr: sentinel_drift_status == 2
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Critical drift detected for {{ $labels.model_name }}"
          description: "Model {{ $labels.model_name }} has been in critical drift status for 5+ minutes"

      - alert: ModelDriftWarning
        expr: sentinel_drift_status == 1
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Warning drift for {{ $labels.model_name }}"
          description: "Model {{ $labels.model_name }} showing drift warning for 15+ minutes"

      - alert: HighPredictionLatency
        expr: histogram_quantile(0.95, rate(sentinel_api_request_duration_seconds_bucket{endpoint="/predictions"}[5m])) > 0.5
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High prediction latency"
          description: "P95 latency for predictions exceeds 500ms"

      - alert: SentinelDown
        expr: up{job="sentinel"} == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Sentinel is down"
          description: "Sentinel API is not responding"
```

### Alertmanager Integration

```yaml
# alertmanager.yml
route:
  receiver: 'slack-notifications'
  routes:
    - match:
        severity: critical
      receiver: 'pagerduty-critical'
    - match:
        severity: warning
      receiver: 'slack-notifications'

receivers:
  - name: 'slack-notifications'
    slack_configs:
      - channel: '#ml-alerts'
        api_url: 'https://hooks.slack.com/services/...'

  - name: 'pagerduty-critical'
    pagerduty_configs:
      - routing_key: 'your-routing-key'
```

## Grafana Alerting

Create alerts directly in Grafana:

1. Open a dashboard panel
2. Click **Edit** → **Alert** tab
3. Configure conditions:

```
WHEN avg() OF query(A, 5m, now) IS ABOVE 0.2
```

4. Add notification channel (Slack, PagerDuty, etc.)

## Best Practices

### 1. Set Appropriate Scrape Intervals

```yaml
# For drift metrics (slow-changing)
scrape_interval: 60s

# For API metrics (fast-changing)
scrape_interval: 15s
```

### 2. Use Recording Rules

For expensive queries:

```yaml
groups:
  - name: sentinel_recording
    rules:
      - record: sentinel:drift_score:avg_by_model
        expr: avg(sentinel_drift_score) by (model_name)

      - record: sentinel:prediction_rate:5m
        expr: rate(sentinel_predictions_total[5m])
```

### 3. Retention Settings

Configure appropriate retention:

```yaml
# prometheus.yml
global:
  scrape_interval: 30s

storage:
  tsdb:
    retention.time: 30d  # Keep 30 days
```

### 4. Label Cardinality

Be mindful of high-cardinality labels:

```python
# Good: bounded labels
sentinel_drift_score{model_name="fraud-detector", feature="amount"}

# Avoid: unbounded labels like prediction_id
```

## Troubleshooting

### Metrics Not Appearing

1. Verify metrics are enabled:
```bash
curl http://localhost:8000/metrics | grep sentinel_
```

2. Check Prometheus targets:
   - Visit http://localhost:9090/targets
   - Ensure Sentinel target is "UP"

3. Check for scrape errors:
```promql
scrape_samples_scraped{job="sentinel"}
```

### Missing Model Metrics

Metrics are populated after:
1. Models are registered
2. Predictions are logged
3. Drift checks run

Trigger a drift check:
```bash
sentinel drift check <model-id>
```

### Grafana Connection Issues

1. Verify datasource:
   - Go to **Configuration** → **Data Sources**
   - Test the Prometheus connection

2. Check network:
```bash
docker exec grafana wget -O- http://prometheus:9090/api/v1/status/runtimeinfo
```

## Next Steps

- [Alerting Setup](/docs/guides/alerting-setup) - Sentinel native alerts
- [Production Deployment](/docs/guides/production-deployment) - Deployment guide
- [API Reference](/docs/api-reference/metrics) - Metrics endpoint details

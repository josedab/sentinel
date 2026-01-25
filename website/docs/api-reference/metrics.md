---
sidebar_position: 6
title: Metrics
description: Prometheus metrics endpoint.
---

# Metrics API

Prometheus-compatible metrics endpoint.

## Get Metrics

<span className="api-method api-method--get">GET</span> `/metrics`

Returns metrics in Prometheus text format.

### Response

```
# HELP sentinel_predictions_total Total predictions logged
# TYPE sentinel_predictions_total counter
sentinel_predictions_total{model_id="abc123",model_name="fraud-detector"} 15234

# HELP sentinel_drift_score Current drift score
# TYPE sentinel_drift_score gauge
sentinel_drift_score{model_id="abc123",model_name="fraud-detector",feature="amount"} 0.1842
sentinel_drift_score{model_id="abc123",model_name="fraud-detector",feature="category"} 0.0521

# HELP sentinel_drift_status Drift status (0=ok, 1=warning, 2=critical)
# TYPE sentinel_drift_status gauge
sentinel_drift_status{model_id="abc123",model_name="fraud-detector"} 1

# HELP sentinel_models_total Total registered models
# TYPE sentinel_models_total gauge
sentinel_models_total 5

# HELP sentinel_alerts_total Total alerts
# TYPE sentinel_alerts_total gauge
sentinel_alerts_total{model_id="abc123",severity="critical",acknowledged="false"} 1
sentinel_alerts_total{model_id="abc123",severity="warning",acknowledged="true"} 3

# HELP sentinel_api_requests_total API requests
# TYPE sentinel_api_requests_total counter
sentinel_api_requests_total{endpoint="/predictions",method="POST",status="200"} 45231
sentinel_api_requests_total{endpoint="/drift/{model_id}/status",method="GET",status="200"} 1234

# HELP sentinel_api_request_duration_seconds API request duration
# TYPE sentinel_api_request_duration_seconds histogram
sentinel_api_request_duration_seconds_bucket{endpoint="/predictions",method="POST",le="0.01"} 40000
sentinel_api_request_duration_seconds_bucket{endpoint="/predictions",method="POST",le="0.05"} 44000
sentinel_api_request_duration_seconds_bucket{endpoint="/predictions",method="POST",le="0.1"} 45000
sentinel_api_request_duration_seconds_bucket{endpoint="/predictions",method="POST",le="+Inf"} 45231
sentinel_api_request_duration_seconds_sum{endpoint="/predictions",method="POST"} 1523.45
sentinel_api_request_duration_seconds_count{endpoint="/predictions",method="POST"} 45231
```

### Example

```bash
curl http://localhost:8000/metrics
```

---

## Available Metrics

### Model Metrics

| Metric | Type | Labels | Description |
|--------|------|--------|-------------|
| `sentinel_predictions_total` | Counter | model_id, model_name | Total predictions logged |
| `sentinel_drift_score` | Gauge | model_id, model_name, feature | Current drift score per feature |
| `sentinel_drift_status` | Gauge | model_id, model_name | Overall drift status (0=ok, 1=warning, 2=critical) |
| `sentinel_models_total` | Gauge | - | Total number of registered models |

### Alert Metrics

| Metric | Type | Labels | Description |
|--------|------|--------|-------------|
| `sentinel_alerts_total` | Gauge | model_id, severity, acknowledged | Total alerts count |
| `sentinel_alerts_unacknowledged` | Gauge | model_id, severity | Unacknowledged alerts |

### API Metrics

| Metric | Type | Labels | Description |
|--------|------|--------|-------------|
| `sentinel_api_requests_total` | Counter | endpoint, method, status | Total API requests |
| `sentinel_api_request_duration_seconds` | Histogram | endpoint, method | Request latency distribution |

---

## Prometheus Configuration

### Basic Scrape Config

```yaml
scrape_configs:
  - job_name: 'sentinel'
    static_configs:
      - targets: ['localhost:8000']
    scrape_interval: 30s
    metrics_path: /metrics
```

### Kubernetes Service Discovery

```yaml
scrape_configs:
  - job_name: 'sentinel'
    kubernetes_sd_configs:
      - role: service
    relabel_configs:
      - source_labels: [__meta_kubernetes_service_label_app]
        regex: sentinel
        action: keep
```

---

## Useful PromQL Queries

### Prediction Rate

```promql
# Predictions per minute
rate(sentinel_predictions_total[5m]) * 60

# By model
rate(sentinel_predictions_total[5m]) * 60 by (model_name)
```

### Drift Monitoring

```promql
# Current drift scores
sentinel_drift_score

# Models with warning or critical drift
sentinel_drift_status >= 1

# Average drift score across features
avg(sentinel_drift_score) by (model_name)

# Max drift score per model
max(sentinel_drift_score) by (model_name)
```

### Alerts

```promql
# Unacknowledged critical alerts
sentinel_alerts_total{severity="critical",acknowledged="false"}

# Total unacknowledged alerts
sum(sentinel_alerts_total{acknowledged="false"}) by (model_id)
```

### API Performance

```promql
# Request rate
rate(sentinel_api_requests_total[5m])

# Error rate
rate(sentinel_api_requests_total{status=~"5.."}[5m])
  / rate(sentinel_api_requests_total[5m]) * 100

# P95 latency
histogram_quantile(0.95,
  rate(sentinel_api_request_duration_seconds_bucket[5m])
) by (endpoint)

# P99 latency
histogram_quantile(0.99,
  rate(sentinel_api_request_duration_seconds_bucket[5m])
)
```

---

## Grafana Dashboard

Import the pre-built dashboard:

1. Go to **Dashboards** → **Import**
2. Upload `deploy/docker/grafana/provisioning/dashboards/sentinel-overview.json`

Or create custom panels with the queries above.

---

## Alerting Rules

Example Prometheus alerting rules:

```yaml
groups:
  - name: sentinel
    rules:
      - alert: CriticalDrift
        expr: sentinel_drift_status == 2
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Critical drift on {{ $labels.model_name }}"

      - alert: HighPredictionLatency
        expr: |
          histogram_quantile(0.95,
            rate(sentinel_api_request_duration_seconds_bucket{endpoint="/predictions"}[5m])
          ) > 0.5
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High prediction latency (>500ms)"
```

---

## Enabling Metrics

Metrics are disabled by default. Enable via:

### Environment Variable

```bash
export SENTINEL_METRICS_ENABLED=true
```

### Configuration

```python
from sentinel.core.config import SentinelConfig, MetricsConfig

config = SentinelConfig(
    metrics=MetricsConfig(
        enabled=True,
        collect_interval_seconds=30,
    )
)
```

### Installation

Requires prometheus_client:

```bash
pip install sentinel-ml[metrics]
```

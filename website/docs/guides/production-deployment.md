---
sidebar_position: 6
title: Production Deployment
description: Best practices for deploying Sentinel in production.
---

# Production Deployment

This guide covers best practices for deploying Sentinel in production environments.

## Architecture Overview

```
                    ┌─────────────────┐
                    │  Load Balancer  │
                    └────────┬────────┘
                             │
              ┌──────────────┼──────────────┐
              │              │              │
        ┌─────▼─────┐  ┌─────▼─────┐  ┌─────▼─────┐
        │ Sentinel  │  │ Sentinel  │  │ Sentinel  │
        │  API #1   │  │  API #2   │  │  API #3   │
        └─────┬─────┘  └─────┬─────┘  └─────┬─────┘
              │              │              │
              └──────────────┼──────────────┘
                             │
                    ┌────────▼────────┐
                    │    Database     │
                    │  (PostgreSQL)   │
                    └─────────────────┘
```

## Deployment Options

### Docker

```yaml
# docker-compose.production.yml
version: '3.8'

services:
  sentinel-api:
    image: ghcr.io/sentinel-ml/sentinel:latest
    ports:
      - "8000:8000"
    environment:
      - SENTINEL_API_HOST=0.0.0.0
      - SENTINEL_API_PORT=8000
      - SENTINEL_API_KEY=${SENTINEL_API_KEY}
      - SENTINEL_STORAGE_TYPE=postgresql
      - SENTINEL_DATABASE_URL=${DATABASE_URL}
      - SENTINEL_METRICS_ENABLED=true
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
    deploy:
      replicas: 3
      resources:
        limits:
          cpus: '1'
          memory: 1G
```

### Kubernetes

```yaml
# deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: sentinel-api
  labels:
    app: sentinel
spec:
  replicas: 3
  selector:
    matchLabels:
      app: sentinel
  template:
    metadata:
      labels:
        app: sentinel
      annotations:
        prometheus.io/scrape: "true"
        prometheus.io/port: "8000"
        prometheus.io/path: "/metrics"
    spec:
      containers:
        - name: sentinel
          image: ghcr.io/sentinel-ml/sentinel:latest
          ports:
            - containerPort: 8000
          env:
            - name: SENTINEL_API_HOST
              value: "0.0.0.0"
            - name: SENTINEL_API_KEY
              valueFrom:
                secretKeyRef:
                  name: sentinel-secrets
                  key: api-key
            - name: SENTINEL_DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: sentinel-secrets
                  key: database-url
          resources:
            requests:
              memory: "512Mi"
              cpu: "250m"
            limits:
              memory: "1Gi"
              cpu: "1"
          livenessProbe:
            httpGet:
              path: /health
              port: 8000
            initialDelaySeconds: 10
            periodSeconds: 30
          readinessProbe:
            httpGet:
              path: /ready
              port: 8000
            initialDelaySeconds: 5
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: sentinel-api
spec:
  selector:
    app: sentinel
  ports:
    - port: 80
      targetPort: 8000
  type: LoadBalancer
```

## Configuration

### Environment Variables

```bash
# Required
SENTINEL_API_HOST=0.0.0.0
SENTINEL_API_PORT=8000
SENTINEL_API_KEY=your-secure-api-key

# Database (production should use PostgreSQL)
SENTINEL_STORAGE_TYPE=postgresql
SENTINEL_DATABASE_URL=postgresql://user:pass@host:5432/sentinel

# Metrics
SENTINEL_METRICS_ENABLED=true
SENTINEL_METRICS_COLLECT_INTERVAL=30

# Drift Detection
SENTINEL_DRIFT_WARNING_THRESHOLD=0.1
SENTINEL_DRIFT_CRITICAL_THRESHOLD=0.2
SENTINEL_DRIFT_CHECK_INTERVAL=300

# Logging
SENTINEL_LOG_LEVEL=INFO
SENTINEL_LOG_FORMAT=json

# Alerting
SENTINEL_SLACK_WEBHOOK_URL=https://hooks.slack.com/...
SENTINEL_PAGERDUTY_ROUTING_KEY=your-key
```

### Configuration File

```yaml
# /etc/sentinel/config.yaml
api:
  host: "0.0.0.0"
  port: 8000
  workers: 4
  cors_origins:
    - "https://dashboard.example.com"

storage:
  type: postgresql
  connection_pool_size: 20
  connection_pool_max_overflow: 10

metrics:
  enabled: true
  collect_interval_seconds: 30

drift:
  default_warning_threshold: 0.1
  default_critical_threshold: 0.2
  check_interval_seconds: 300
  min_samples: 100

alerts:
  cooldown_minutes: 60
  channels:
    - type: slack
      webhook_url: "${SENTINEL_SLACK_WEBHOOK_URL}"
    - type: pagerduty
      routing_key: "${SENTINEL_PAGERDUTY_ROUTING_KEY}"
```

## Database

### PostgreSQL Setup

```sql
-- Create database and user
CREATE DATABASE sentinel;
CREATE USER sentinel_user WITH ENCRYPTED PASSWORD 'secure_password';
GRANT ALL PRIVILEGES ON DATABASE sentinel TO sentinel_user;

-- Enable extensions
\c sentinel
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
```

### Connection Pooling

Use PgBouncer for connection pooling:

```ini
# pgbouncer.ini
[databases]
sentinel = host=db-primary port=5432 dbname=sentinel

[pgbouncer]
pool_mode = transaction
max_client_conn = 1000
default_pool_size = 20
```

### Migrations

```bash
# Run migrations
sentinel-migrate upgrade

# Check migration status
sentinel-migrate status
```

## Security

### API Authentication

Always enable API key authentication in production:

```python
from sentinel.core.config import set_config, SentinelConfig, APIConfig

config = SentinelConfig(
    api=APIConfig(
        api_key="your-secure-key",  # Required for all requests
        api_key_header="X-API-Key",
    )
)
```

### HTTPS

Always use HTTPS. Configure via reverse proxy:

```nginx
# nginx.conf
server {
    listen 443 ssl;
    server_name sentinel.example.com;

    ssl_certificate /etc/ssl/certs/sentinel.crt;
    ssl_certificate_key /etc/ssl/private/sentinel.key;

    location / {
        proxy_pass http://sentinel-api:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

### Network Policies

```yaml
# network-policy.yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: sentinel-network-policy
spec:
  podSelector:
    matchLabels:
      app: sentinel
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: ml-service
      ports:
        - port: 8000
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: postgresql
      ports:
        - port: 5432
```

## Monitoring

### Health Checks

```bash
# Liveness: Is the service running?
curl http://localhost:8000/health

# Readiness: Can it handle requests?
curl http://localhost:8000/ready
```

### Prometheus Metrics

Key metrics to monitor:

```promql
# Service health
up{job="sentinel"}

# Request rate
rate(sentinel_api_requests_total[5m])

# Error rate
rate(sentinel_api_requests_total{status=~"5.."}[5m])

# Latency P95
histogram_quantile(0.95, rate(sentinel_api_request_duration_seconds_bucket[5m]))

# Drift status
sentinel_drift_status
```

### Alerting Rules

```yaml
# prometheus-alerts.yaml
groups:
  - name: sentinel
    rules:
      - alert: SentinelDown
        expr: up{job="sentinel"} == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Sentinel is down"

      - alert: HighErrorRate
        expr: rate(sentinel_api_requests_total{status=~"5.."}[5m]) > 0.1
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High error rate on Sentinel API"

      - alert: HighLatency
        expr: histogram_quantile(0.95, rate(sentinel_api_request_duration_seconds_bucket[5m])) > 1
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High latency on Sentinel API"
```

## Scaling

### Horizontal Scaling

Sentinel is stateless—scale horizontally:

```yaml
# HPA configuration
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: sentinel-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: sentinel-api
  minReplicas: 3
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
    - type: Resource
      resource:
        name: memory
        target:
          type: Utilization
          averageUtilization: 80
```

### Database Scaling

For high-volume prediction logging:

1. **Read replicas**: Route drift checks to replicas
2. **Partitioning**: Partition predictions by model_id and time
3. **Archiving**: Archive old predictions to cold storage

```sql
-- Partition predictions by month
CREATE TABLE predictions (
    id UUID PRIMARY KEY,
    model_id UUID,
    created_at TIMESTAMP
) PARTITION BY RANGE (created_at);

CREATE TABLE predictions_2024_01 PARTITION OF predictions
    FOR VALUES FROM ('2024-01-01') TO ('2024-02-01');
```

## High Availability

### Multi-Region Deployment

```yaml
# Kubernetes multi-region
apiVersion: apps/v1
kind: Deployment
metadata:
  name: sentinel-api
spec:
  replicas: 3
  template:
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: sentinel
```

### Database Replication

```yaml
# PostgreSQL with streaming replication
primary:
  host: db-primary.region-a.example.com
replicas:
  - host: db-replica.region-b.example.com
    read_only: true
```

## Backup & Recovery

### Database Backups

```bash
# Daily backup
pg_dump sentinel > sentinel_$(date +%Y%m%d).sql

# Restore
psql sentinel < sentinel_20240115.sql
```

### Configuration Backup

Store configuration in version control:

```bash
# Backup secrets (encrypted)
kubectl get secret sentinel-secrets -o yaml | \
  kubeseal --cert sealed-secrets.pem > sealed-secrets.yaml
```

## Performance Tuning

### API Workers

```bash
# Increase workers for more concurrent requests
SENTINEL_API_WORKERS=4
```

### Batch Processing

```python
# Use batch endpoints for high volume
client.log_predictions_batch(
    model_id=model.id,
    predictions=batch,  # Up to 1000 predictions
)
```

### Caching

Enable caching for drift status:

```yaml
cache:
  enabled: true
  backend: redis
  url: redis://redis:6379/0
  ttl_seconds: 60
```

## Troubleshooting

### Common Issues

**High memory usage:**
```bash
# Check for memory leaks
kubectl top pods -l app=sentinel

# Increase limits if needed
resources:
  limits:
    memory: "2Gi"
```

**Slow drift checks:**
```sql
-- Add indexes
CREATE INDEX idx_predictions_model_time ON predictions(model_id, created_at);
```

**Connection exhaustion:**
```python
# Increase pool size
storage=StorageConfig(
    connection_pool_size=50,
)
```

## Checklist

Before going to production:

- [ ] API key authentication enabled
- [ ] HTTPS configured
- [ ] PostgreSQL database (not SQLite)
- [ ] Connection pooling configured
- [ ] Health checks implemented
- [ ] Prometheus metrics enabled
- [ ] Alerting configured
- [ ] Backups scheduled
- [ ] HPA configured
- [ ] Resource limits set
- [ ] Network policies applied
- [ ] Logging to central system
- [ ] Runbooks documented

## Next Steps

- [Troubleshooting](/docs/troubleshooting/common-issues) - Debug production issues
- [API Reference](/docs/api-reference/overview) - Full API documentation
- [Configuration](/docs/configuration/environment-variables) - All config options

# Production Deployment Guide

This guide covers deploying Sentinel ML Monitoring Platform in production environments.

## Deployment Options

Sentinel can be deployed in several configurations:

| Method | Best For | Complexity |
|--------|----------|------------|
| Docker Compose | Small teams, single server | Low |
| Kubernetes | Scalable, multi-node | Medium |
| Managed Cloud | Minimal ops overhead | Low-Medium |

## Prerequisites

- Docker 20.10+ and Docker Compose v2
- 2+ CPU cores, 4GB+ RAM (minimum)
- Persistent storage for database
- Network access from ML services

---

## Docker Compose Deployment

### Basic Setup

1. **Create deployment directory:**

```bash
mkdir sentinel-deployment && cd sentinel-deployment
```

2. **Create `docker-compose.yml`:**

```yaml
version: "3.8"

services:
  api:
    image: sentinel-ml:latest
    ports:
      - "8000:8000"
    environment:
      - SENTINEL_API_HOST=0.0.0.0
      - SENTINEL_API_PORT=8000
      - SENTINEL_STORAGE_SQLITE_PATH=/data/sentinel.db
      - SENTINEL_LOG_LEVEL=INFO
    volumes:
      - sentinel-data:/data
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3
    restart: unless-stopped

  dashboard:
    image: sentinel-ml:latest
    command: ["streamlit", "run", "sentinel/dashboard/app.py", "--server.port=8501", "--server.address=0.0.0.0"]
    ports:
      - "8501:8501"
    environment:
      - SENTINEL_DASHBOARD_API_URL=http://api:8000
    depends_on:
      - api
    restart: unless-stopped

volumes:
  sentinel-data:
```

3. **Build and start:**

```bash
# Build image (from sentinel repository)
docker build -t sentinel-ml:latest .

# Start services
docker compose up -d

# View logs
docker compose logs -f
```

### Production Configuration

For production, add these configurations:

```yaml
services:
  api:
    # ... previous config ...
    environment:
      # Security
      - SENTINEL_API_KEY=${SENTINEL_API_KEY}

      # Performance
      - SENTINEL_API_WORKERS=4

      # Alerting (optional)
      - SENTINEL_SLACK_WEBHOOK_URL=${SLACK_WEBHOOK}
      - SENTINEL_SMTP_HOST=smtp.example.com
      - SENTINEL_SMTP_FROM_EMAIL=alerts@example.com

    deploy:
      resources:
        limits:
          cpus: "2"
          memory: 4G
        reservations:
          cpus: "1"
          memory: 2G

  # Add reverse proxy for HTTPS
  nginx:
    image: nginx:alpine
    ports:
      - "443:443"
      - "80:80"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
      - ./certs:/etc/nginx/certs:ro
    depends_on:
      - api
      - dashboard
```

---

## Kubernetes Deployment

### Helm Chart (Recommended)

```bash
# Add Sentinel Helm repository
helm repo add sentinel https://your-org.github.io/sentinel-charts
helm repo update

# Install with custom values
helm install sentinel sentinel/sentinel \
  --namespace monitoring \
  --create-namespace \
  --values values.yaml
```

**Example `values.yaml`:**

```yaml
api:
  replicas: 3
  resources:
    requests:
      cpu: 500m
      memory: 1Gi
    limits:
      cpu: 2
      memory: 4Gi

  config:
    logLevel: INFO
    apiKey:
      secretName: sentinel-secrets
      key: api-key

dashboard:
  replicas: 1
  resources:
    requests:
      cpu: 200m
      memory: 512Mi

storage:
  type: sqlite  # or postgresql
  persistence:
    enabled: true
    size: 10Gi
    storageClass: standard

ingress:
  enabled: true
  className: nginx
  hosts:
    - host: sentinel.example.com
      paths:
        - path: /api
          service: api
        - path: /
          service: dashboard
  tls:
    - secretName: sentinel-tls
      hosts:
        - sentinel.example.com

alerting:
  slack:
    enabled: true
    webhookUrlSecret: sentinel-secrets
```

### Manual Kubernetes Manifests

If not using Helm, apply these manifests:

```yaml
# namespace.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: sentinel
---
# configmap.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: sentinel-config
  namespace: sentinel
data:
  SENTINEL_API_HOST: "0.0.0.0"
  SENTINEL_LOG_LEVEL: "INFO"
---
# deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: sentinel-api
  namespace: sentinel
spec:
  replicas: 3
  selector:
    matchLabels:
      app: sentinel-api
  template:
    metadata:
      labels:
        app: sentinel-api
    spec:
      containers:
        - name: api
          image: sentinel-ml:latest
          ports:
            - containerPort: 8000
          envFrom:
            - configMapRef:
                name: sentinel-config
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
          resources:
            requests:
              cpu: 500m
              memory: 1Gi
            limits:
              cpu: 2
              memory: 4Gi
---
# service.yaml
apiVersion: v1
kind: Service
metadata:
  name: sentinel-api
  namespace: sentinel
spec:
  selector:
    app: sentinel-api
  ports:
    - port: 8000
      targetPort: 8000
```

---

## Security Considerations

### API Authentication

Always enable API key authentication in production:

```bash
# Generate a secure API key
export SENTINEL_API_KEY=$(openssl rand -hex 32)
```

Clients must include the key in requests:

```bash
curl -H "X-API-Key: $SENTINEL_API_KEY" http://sentinel.example.com/api/models
```

### Network Security

1. **Use HTTPS** - Always terminate TLS at load balancer or reverse proxy
2. **Network policies** - Restrict pod-to-pod communication in Kubernetes
3. **Firewall rules** - Only expose necessary ports

### Secrets Management

Store sensitive values securely:

```yaml
# Kubernetes Secret
apiVersion: v1
kind: Secret
metadata:
  name: sentinel-secrets
type: Opaque
stringData:
  api-key: "${SENTINEL_API_KEY}"
  slack-webhook: "${SLACK_WEBHOOK_URL}"
  smtp-password: "${SMTP_PASSWORD}"
```

---

## Monitoring the Monitor

### Health Endpoints

- `GET /health` - Basic health check
- `GET /ready` - Readiness with component status

### Prometheus Metrics

Sentinel exposes metrics at `/metrics`:

```yaml
# Prometheus scrape config
- job_name: sentinel
  static_configs:
    - targets: ["sentinel-api:8000"]
  metrics_path: /metrics
```

Key metrics:
- `sentinel_predictions_total` - Total predictions logged
- `sentinel_drift_checks_total` - Drift checks performed
- `sentinel_api_request_duration_seconds` - API latency

### Logging

Configure structured JSON logging for production:

```bash
SENTINEL_LOG_LEVEL=INFO
SENTINEL_LOG_FORMAT=json
```

Integrate with your log aggregation (ELK, Loki, CloudWatch).

---

## Backup and Recovery

### SQLite Backup

```bash
# Backup
docker exec sentinel-api sqlite3 /data/sentinel.db ".backup '/data/backup.db'"

# Restore
docker exec sentinel-api cp /data/backup.db /data/sentinel.db
```

### Automated Backups

Add a backup sidecar or CronJob:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: sentinel-backup
spec:
  schedule: "0 2 * * *"  # Daily at 2 AM
  jobTemplate:
    spec:
      template:
        spec:
          containers:
            - name: backup
              image: alpine
              command:
                - /bin/sh
                - -c
                - |
                  sqlite3 /data/sentinel.db ".backup /backups/sentinel-$(date +%Y%m%d).db"
              volumeMounts:
                - name: data
                  mountPath: /data
                - name: backups
                  mountPath: /backups
```

---

## Scaling Guidelines

| Predictions/hour | API Replicas | CPU/Replica | Memory/Replica |
|------------------|--------------|-------------|----------------|
| < 10,000         | 1            | 1 core      | 2 GB           |
| 10,000 - 100,000 | 2-3          | 2 cores     | 4 GB           |
| 100,000 - 1M     | 4-6          | 2 cores     | 4 GB           |
| > 1M             | 8+           | 4 cores     | 8 GB           |

For very high volumes, consider:
- Horizontal pod autoscaling (HPA)
- Time-series database backend (InfluxDB, TimescaleDB)
- Message queue for prediction ingestion (Kafka, Redis Streams)

---

## Troubleshooting

### Common Issues

**API not starting:**
```bash
# Check logs
docker compose logs api

# Verify database permissions
ls -la /data/sentinel.db
```

**Dashboard can't connect to API:**
```bash
# Verify network connectivity
docker exec sentinel-dashboard curl http://api:8000/health
```

**High memory usage:**
```bash
# Check prediction volume
curl http://localhost:8000/api/v1/stats

# Consider increasing batch processing interval
SENTINEL_MONITORING_BATCH_SIZE=2000
```

### Support

- [GitHub Issues](https://github.com/your-org/sentinel/issues)
- [Discussions](https://github.com/your-org/sentinel/discussions)

---
sidebar_position: 12
title: Kubernetes Operator
description: Deploy and manage Sentinel on Kubernetes with the operator.
---

# Kubernetes Operator

The Sentinel Kubernetes Operator provides automated deployment, scaling, and management of Sentinel components in Kubernetes clusters.

## Overview

The operator manages these custom resources:

- **SentinelCluster** - Core Sentinel deployment
- **MonitoredModel** - Model registration and configuration
- **DriftPolicy** - Drift detection policies
- **AlertPolicy** - Alert routing rules

```mermaid
graph TB
    subgraph "Kubernetes Cluster"
        A[Sentinel Operator] --> B[SentinelCluster CR]
        A --> C[MonitoredModel CR]
        A --> D[DriftPolicy CR]
        A --> E[AlertPolicy CR]

        B --> F[API Deployment]
        B --> G[Dashboard Deployment]
        B --> H[Worker Deployment]

        F --> I[(Storage)]
        H --> J[Drift Detection Jobs]
    end
```

## Installation

### Using Helm

```bash
# Add Sentinel Helm repository
helm repo add sentinel https://sentinel-ml.github.io/helm-charts
helm repo update

# Install operator
helm install sentinel-operator sentinel/sentinel-operator \
    --namespace sentinel-system \
    --create-namespace

# Verify installation
kubectl get pods -n sentinel-system
```

### Using kubectl

```bash
# Install CRDs
kubectl apply -f https://github.com/sentinel-ml/sentinel-operator/releases/latest/download/crds.yaml

# Install operator
kubectl apply -f https://github.com/sentinel-ml/sentinel-operator/releases/latest/download/operator.yaml
```

## Custom Resource Definitions

### SentinelCluster

Deploy a Sentinel cluster:

```yaml
apiVersion: sentinel.ml/v1
kind: SentinelCluster
metadata:
  name: production
  namespace: sentinel
spec:
  # API configuration
  api:
    replicas: 3
    resources:
      requests:
        memory: "512Mi"
        cpu: "250m"
      limits:
        memory: "1Gi"
        cpu: "1000m"

  # Dashboard
  dashboard:
    enabled: true
    replicas: 1

  # Workers for background processing
  workers:
    replicas: 2
    resources:
      requests:
        memory: "256Mi"
        cpu: "100m"

  # Storage configuration
  storage:
    type: postgresql
    secretRef:
      name: sentinel-db-credentials

  # Ingress
  ingress:
    enabled: true
    hostname: sentinel.example.com
    tls:
      enabled: true
      secretName: sentinel-tls

  # Authentication
  authentication:
    enabled: true
    provider: oidc
    oidcConfig:
      issuerUrl: https://auth.example.com
      clientId: sentinel
      clientSecretRef:
        name: sentinel-oidc-secret

  # Observability
  observability:
    metrics:
      enabled: true
      serviceMonitor: true
    tracing:
      enabled: true
      jaegerEndpoint: http://jaeger:14268/api/traces
```

### MonitoredModel

Register a model for monitoring:

```yaml
apiVersion: sentinel.ml/v1
kind: MonitoredModel
metadata:
  name: fraud-detector
  namespace: sentinel
spec:
  # Model identification
  displayName: "Fraud Detection Model"
  version: "1.2.0"
  description: "Production fraud detection model"

  # Feature definitions
  features:
    - name: amount
      dataType: numeric
    - name: merchant_category
      dataType: categorical
      categories: ["retail", "food", "travel", "entertainment"]
    - name: hour
      dataType: numeric

  # Prediction type
  predictionType: classification
  classes: ["legitimate", "fraud"]

  # Reference data source
  referenceData:
    source: s3
    bucket: ml-training-data
    key: fraud-model/reference.parquet
    secretRef:
      name: aws-credentials

  # Drift detection
  driftDetection:
    enabled: true
    schedule: "*/30 * * * *"  # Every 30 minutes
    method: psi
    warningThreshold: 0.1
    criticalThreshold: 0.2

  # Alerting
  alertPolicy: fraud-alerts

  # Labels for organization
  labels:
    team: fraud-prevention
    environment: production
```

### DriftPolicy

Define drift detection policies:

```yaml
apiVersion: sentinel.ml/v1
kind: DriftPolicy
metadata:
  name: default-policy
  namespace: sentinel
spec:
  # Apply to models with matching labels
  modelSelector:
    matchLabels:
      environment: production

  # Detection configuration
  detection:
    # Schedule
    schedule: "*/15 * * * *"

    # Window settings
    windowSize: 10000
    minSamples: 100

    # Feature-level configuration
    features:
      numeric:
        method: ks_test
        warningThreshold: 0.1
        criticalThreshold: 0.2
      categorical:
        method: chi_square
        warningThreshold: 0.1
        criticalThreshold: 0.2

    # Prediction drift
    predictionDrift:
      enabled: true
      method: psi
      warningThreshold: 0.1
      criticalThreshold: 0.2

  # Actions on drift detection
  actions:
    onWarning:
      - type: notify
        channel: slack
    onCritical:
      - type: notify
        channel: pagerduty
      - type: updateReference
        windowSize: 5000
```

### AlertPolicy

Configure alert routing:

```yaml
apiVersion: sentinel.ml/v1
kind: AlertPolicy
metadata:
  name: fraud-alerts
  namespace: sentinel
spec:
  # Channels
  channels:
    slack:
      webhookSecretRef:
        name: slack-webhook
      channel: "#ml-alerts"

    pagerduty:
      routingKeySecretRef:
        name: pagerduty-key
      severity: critical

    email:
      smtpSecretRef:
        name: smtp-credentials
      recipients:
        - ml-team@example.com

  # Routing rules
  routing:
    - severity: critical
      channels: [slack, pagerduty, email]
    - severity: warning
      channels: [slack]
    - severity: info
      channels: [slack]

  # Deduplication
  deduplication:
    windowSeconds: 3600
    maxAlertsPerWindow: 3

  # Silencing
  silencing:
    - matchers:
        model: "test-*"
      duration: 24h
```

## Deployment Patterns

### Single Namespace

All resources in one namespace:

```yaml
apiVersion: sentinel.ml/v1
kind: SentinelCluster
metadata:
  name: production
  namespace: sentinel
spec:
  # ...
```

### Multi-Tenant

Separate namespaces per team:

```yaml
# Team A cluster
apiVersion: sentinel.ml/v1
kind: SentinelCluster
metadata:
  name: team-a
  namespace: sentinel-team-a
spec:
  tenantId: team-a
  # ...

---
# Team B cluster
apiVersion: sentinel.ml/v1
kind: SentinelCluster
metadata:
  name: team-b
  namespace: sentinel-team-b
spec:
  tenantId: team-b
  # ...
```

### High Availability

Production-grade deployment:

```yaml
apiVersion: sentinel.ml/v1
kind: SentinelCluster
metadata:
  name: production-ha
spec:
  api:
    replicas: 3
    podAntiAffinity: true
    topologySpreadConstraints:
      - maxSkew: 1
        topologyKey: topology.kubernetes.io/zone
        whenUnsatisfiable: DoNotSchedule

  workers:
    replicas: 3
    podAntiAffinity: true

  storage:
    type: postgresql
    highAvailability:
      enabled: true
      replicas: 2
```

## Operator Commands

### kubectl sentinel plugin

```bash
# Install kubectl plugin
kubectl krew install sentinel

# List clusters
kubectl sentinel clusters

# List models
kubectl sentinel models -n sentinel

# Check model status
kubectl sentinel model status fraud-detector

# Trigger drift check
kubectl sentinel model check fraud-detector

# View recent drift reports
kubectl sentinel model reports fraud-detector --limit 10
```

### Using API

```bash
# Port forward to API
kubectl port-forward svc/sentinel-api 8000:8000 -n sentinel

# Use Sentinel CLI
sentinel-cli models list
sentinel-cli drift check fraud-detector
```

## Observability

### Metrics

The operator exposes Prometheus metrics:

```yaml
# ServiceMonitor for Prometheus Operator
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: sentinel
spec:
  selector:
    matchLabels:
      app: sentinel
  endpoints:
    - port: metrics
      interval: 30s
```

Key metrics:
- `sentinel_predictions_total` - Total predictions logged
- `sentinel_drift_score` - Current drift scores by model/feature
- `sentinel_drift_checks_total` - Drift checks performed
- `sentinel_alerts_total` - Alerts sent

### Dashboards

Import Grafana dashboards:

```bash
kubectl apply -f https://github.com/sentinel-ml/sentinel-operator/releases/latest/download/grafana-dashboards.yaml
```

## Troubleshooting

### Check Operator Logs

```bash
kubectl logs -l app=sentinel-operator -n sentinel-system -f
```

### Check Model Status

```bash
kubectl describe monitoredmodel fraud-detector -n sentinel
```

### Check Events

```bash
kubectl get events -n sentinel --sort-by='.lastTimestamp'
```

### Debug Drift Detection

```bash
# View worker logs
kubectl logs -l app=sentinel-worker -n sentinel -f

# Check drift job status
kubectl get jobs -l app=sentinel-drift -n sentinel
```

## Best Practices

### Resource Management

- Set appropriate resource limits
- Use HorizontalPodAutoscaler for API
- Configure PodDisruptionBudgets

### Security

- Enable authentication
- Use network policies
- Rotate secrets regularly
- Use RBAC for model management

### Upgrades

```bash
# Upgrade operator
helm upgrade sentinel-operator sentinel/sentinel-operator \
    --namespace sentinel-system

# Operator handles rolling upgrades of managed resources
```

## Related Documentation

- [Production Deployment](/docs/guides/production-deployment) - General deployment guide
- [Prometheus/Grafana](/docs/guides/prometheus-grafana) - Monitoring setup
- [Multitenancy](/docs/guides/multitenancy) - Multi-tenant configuration

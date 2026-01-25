---
sidebar_position: 3
title: FAQ
description: Frequently asked questions about Sentinel.
---

# Frequently Asked Questions

## General

### What is Sentinel?

Sentinel is a real-time ML monitoring platform for detecting data drift, feature drift, and prediction distribution changes in machine learning models.

### How is Sentinel different from other ML monitoring tools?

Sentinel focuses on:
- **Simplicity**: Easy to integrate with any ML framework
- **Statistical rigor**: Multiple drift detection algorithms (KS Test, PSI, etc.)
- **Production-ready**: Native Prometheus metrics, alerting, and SDKs
- **Flexibility**: Works with any model, any framework

### Is Sentinel open source?

Yes, Sentinel is open source under the MIT license.

### What ML frameworks does Sentinel support?

Sentinel is framework-agnostic. It works with:
- scikit-learn
- PyTorch
- TensorFlow
- XGBoost
- Custom models
- Any model that produces predictions

## Installation

### What are the system requirements?

- Python 3.10+
- pip 21.0+
- 512MB RAM minimum (2GB recommended for production)
- SQLite or PostgreSQL for storage

### Can I use Sentinel without Docker?

Yes, install directly with pip:
```bash
pip install sentinel-ml
sentinel-api
```

### How do I install specific extras?

```bash
pip install sentinel-ml[cli]      # CLI
pip install sentinel-ml[metrics]  # Prometheus
pip install sentinel-ml[mlflow]   # MLflow integration
pip install sentinel-ml[all]      # Everything
```

## Drift Detection

### What drift detection algorithms does Sentinel support?

- **KS Test**: Kolmogorov-Smirnov test for numeric features
- **PSI**: Population Stability Index (numeric and categorical)
- **JS Divergence**: Jensen-Shannon divergence
- **Chi-Square**: For categorical features

### How much data do I need for drift detection?

- **Minimum**: 100 samples
- **Recommended**: 500+ samples
- **Ideal**: 1000+ samples for stable results

### What thresholds should I use?

| Use Case | Warning | Critical |
|----------|---------|----------|
| Healthcare/Finance | 0.05 | 0.10 |
| General | 0.10 | 0.20 |
| Recommendations | 0.20 | 0.30 |

### Can I detect concept drift?

Sentinel detects **data drift** (input distribution changes). For concept drift (relationship changes), you need to:
1. Track model performance metrics separately
2. Compare predictions to ground truth when available

### How often should I check for drift?

Depends on data volume:
- **Low volume** (under 100 predictions/hour): Every 4-6 hours
- **Medium volume**: Every 1-2 hours
- **High volume** (over 1000/hour): Every 15-30 minutes

## Performance

### What throughput can Sentinel handle?

- **SQLite**: ~100 predictions/second
- **PostgreSQL**: ~10,000 predictions/second

Use batch logging for highest throughput.

### Does Sentinel add latency to predictions?

With async logging, Sentinel adds less than 1ms to prediction latency. Use:
```python
@monitor_prediction(model_id=model.id, async_log=True)
```

### Can Sentinel scale horizontally?

Yes, the API is stateless. Run multiple instances behind a load balancer with a shared PostgreSQL database.

## Integration

### Can I use Sentinel with MLflow?

Yes, Sentinel has native MLflow integration:
```python
from sentinel.integrations.mlflow import MLflowIntegration
integration = MLflowIntegration(mlflow_uri, sentinel_client)
integration.sync_models(stage="Production")
```

### Can I use Sentinel with Kubernetes?

Yes. Use the Go SDK for Kubernetes-native deployments:
```go
client := sentinel.NewClient(sentinel.WithBaseURL("http://sentinel:8000"))
```

Helm charts are available in the repository.

### How do I integrate with Prometheus?

Enable metrics and scrape the `/metrics` endpoint:
```yaml
scrape_configs:
  - job_name: 'sentinel'
    static_configs:
      - targets: ['localhost:8000']
```

## Storage

### Should I use SQLite or PostgreSQL?

- **SQLite**: Development, small deployments, < 100 pred/sec
- **PostgreSQL**: Production, high volume, high availability

### How long should I retain data?

Recommendations:
- **Predictions**: 30-90 days
- **Drift reports**: 90-180 days
- **Alerts**: 365 days

### Can I use MySQL or MongoDB?

Currently, Sentinel supports SQLite and PostgreSQL. Other backends may be added in future versions.

## Alerting

### What alert channels are supported?

- Slack
- PagerDuty
- Email (SMTP)
- Webhooks (custom integrations)

### How do I avoid alert fatigue?

1. Set appropriate thresholds
2. Use cooldown periods (default 60 minutes)
3. Enable warning alerts only for critical models
4. Acknowledge expected drift

### Can I route alerts to different teams?

Yes, configure different channels per model:
```python
# Critical models → PagerDuty + Slack
# Standard models → Slack only
```

## Security

### How do I secure the API?

1. Enable API key authentication
2. Use HTTPS (via reverse proxy)
3. Configure CORS appropriately
4. Use network policies in Kubernetes

### Is data encrypted?

- **In transit**: Use HTTPS
- **At rest**: Use encrypted storage (PostgreSQL with encryption, encrypted volumes)

### Can I use Sentinel in HIPAA/SOC2 environments?

Sentinel can be deployed in compliance environments with proper configuration. Consult your compliance team for specific requirements.

## Troubleshooting

### Why is drift always "unknown"?

1. No reference data set
2. Insufficient predictions logged
3. Feature mismatch between model and predictions

### Why are alerts not being sent?

1. Alerts not enabled on model
2. Alert channel misconfigured
3. Alert in cooldown period
4. Drift below threshold

### How do I debug connection issues?

```bash
sentinel doctor
```

## Contributing

### How can I contribute?

1. Fork the repository
2. Create a feature branch
3. Submit a pull request

See [CONTRIBUTING.md](https://github.com/sentinel-ml/sentinel/blob/main/CONTRIBUTING.md).

### Where do I report bugs?

File issues at https://github.com/sentinel-ml/sentinel/issues

### Is there a roadmap?

Yes, see the [GitHub project board](https://github.com/sentinel-ml/sentinel/projects) for planned features.

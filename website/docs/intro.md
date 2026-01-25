---
slug: /
sidebar_position: 1
title: Introduction
description: Sentinel is a real-time ML monitoring platform for detecting data drift, feature drift, and prediction distribution changes.
---

# Introduction to Sentinel

Sentinel is a production-ready framework for detecting **data drift**, **feature drift**, and **prediction distribution changes** in machine learning models. It helps you monitor your ML models in production and catch issues before they impact your users.

## Why Sentinel?

Machine learning models degrade over time. The data they were trained on inevitably differs from the data they see in production. This phenomenon, known as **data drift**, can cause your model's performance to silently deteriorate.

Sentinel provides:

- **Real-time drift detection** using statistical algorithms (KS Test, PSI, JS Divergence, Chi-Square)
- **Per-feature monitoring** with automatic type inference
- **Flexible alerting** via Slack, PagerDuty, email, or webhooks
- **Native Prometheus metrics** for enterprise monitoring
- **Multiple SDKs** - Python, Go, and CLI for ops workflows
- **MLflow integration** for seamless ML pipeline connection

## How It Works

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   ML Model      │────▶│    Sentinel     │────▶│    Alerting     │
│   Predictions   │     │   Monitoring    │     │    (Slack, etc) │
└─────────────────┘     └─────────────────┘     └─────────────────┘
         │                      │                        │
         │                      ▼                        │
         │              ┌─────────────────┐             │
         │              │   Prometheus    │             │
         │              │   /metrics      │             │
         │              └─────────────────┘             │
         │                      │                        │
         ▼                      ▼                        ▼
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   Reference     │     │   Dashboard     │     │    Grafana      │
│   Data          │     │   (Streamlit)   │     │   Dashboards    │
└─────────────────┘     └─────────────────┘     └─────────────────┘
```

1. **Register your model** with its features and their types
2. **Set reference data** from your training/validation set
3. **Log predictions** using the SDK or API
4. **Sentinel monitors** for distribution changes
5. **Get alerted** when drift is detected

## Quick Example

```python
from sentinel.sdk import SentinelClient
from sentinel.core.models import Feature
from sentinel.core.types import DataType

# Connect to Sentinel
client = SentinelClient("http://localhost:8000")

# Register your model
model = client.register_model(
    name="fraud-detector",
    version="1.0.0",
    features=[
        Feature(name="transaction_amount", data_type=DataType.NUMERIC),
        Feature(name="merchant_category", data_type=DataType.CATEGORICAL),
    ],
)

# Set reference data from training
client.set_reference_data(
    model_id=model.id,
    feature_statistics={
        "transaction_amount": {"mean": 150, "std": 200},
        "merchant_category": {"categories": ["retail", "food", "travel"]},
    },
    n_samples=10000,
)

# Log predictions in production
client.log_prediction(
    model_id=model.id,
    features={"transaction_amount": 250, "merchant_category": "retail"},
    prediction=0,
)

# Check drift status
status = client.get_drift_status(model.id)
print(f"Drift status: {status['status']}")
```

## Key Features

| Feature | Description |
|---------|-------------|
| **Drift Detection** | KS Test, PSI, JS Divergence, Chi-Square algorithms |
| **Feature Monitoring** | Per-feature tracking with automatic type inference |
| **REST API** | FastAPI-based with OpenAPI documentation |
| **Python SDK** | Sync and async clients with decorators |
| **Go SDK** | Native Go client for Kubernetes deployments |
| **CLI** | Full-featured command-line interface |
| **Prometheus Metrics** | Native `/metrics` endpoint |
| **MLflow Integration** | Sync models from MLflow registry |
| **Alerting** | Slack, PagerDuty, email, webhooks |
| **Dashboard** | Streamlit-based visualization |

## Next Steps

- [Installation](/docs/getting-started/installation) - Install Sentinel
- [Quickstart](/docs/getting-started/quickstart) - Get up and running in 5 minutes
- [Docker Quickstart](/docs/getting-started/docker-quickstart) - One-command demo setup
- [Core Concepts](/docs/core-concepts/drift-detection) - Understand drift detection

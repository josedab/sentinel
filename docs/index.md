# Sentinel ML Monitoring Platform

[![CI](https://github.com/sentinel-ml/sentinel/actions/workflows/ci.yml/badge.svg)](https://github.com/sentinel-ml/sentinel/actions/workflows/ci.yml)
[![codecov](https://codecov.io/gh/sentinel-ml/sentinel/branch/main/graph/badge.svg)](https://codecov.io/gh/sentinel-ml/sentinel)
[![PyPI version](https://badge.fury.io/py/sentinel-ml.svg)](https://badge.fury.io/py/sentinel-ml)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Sentinel is a production-ready framework for detecting data drift, feature drift, and prediction distribution changes in machine learning models.

## Features

- **Drift Detection Algorithms**: KS Test, PSI, JS Divergence, Chi-Square
- **Feature Monitoring**: Per-feature drift tracking with automatic type inference
- **Prediction Monitoring**: Output distribution and probability tracking
- **REST API**: FastAPI-based API with OpenAPI documentation
- **Python SDK**: Sync and async clients with decorators for automatic logging
- **Alerting**: Email, Slack, PagerDuty, and webhook integrations
- **Dashboard**: Streamlit-based visualization dashboard
- **Storage**: SQLite (MVP) with in-memory option for testing

## Quick Start

```bash
# Install Sentinel
pip install sentinel-ml[all]

# Start the API server
sentinel-api

# Start the dashboard
sentinel-dashboard
```

```python
from sentinel.sdk import SentinelClient
from sentinel.core.models import Feature
from sentinel.core.types import DataType

# Connect to Sentinel
client = SentinelClient("http://localhost:8000")

# Register a model
model = client.register_model(
    name="my-classifier",
    features=[
        Feature(name="age", data_type=DataType.NUMERIC),
        Feature(name="income", data_type=DataType.NUMERIC),
    ],
)

# Log predictions
client.log_prediction(
    model_id=model.id,
    features={"age": 28, "income": 45000},
    prediction=1,
)

# Check for drift
status = client.get_drift_status(model.id)
print(f"Drift Status: {status['status']}")
```

## Why Sentinel?

| Feature | Sentinel | Other Tools |
|---------|----------|-------------|
| Real-time API | Yes | Often batch-only |
| Easy Setup | pip install + run | Complex configuration |
| Self-hosted | Yes | Cloud-dependent |
| Alerting Built-in | Yes | Usually separate |
| Dashboard Included | Yes | Requires Grafana/etc |

## Architecture Overview

```
+----------------+     +---------------+     +-----------------+
|  Your Model    | --> |  Sentinel SDK | --> |  Sentinel API   |
+----------------+     +---------------+     +-----------------+
                                                     |
                              +----------------------+
                              |                      |
                    +---------v---------+  +--------v--------+
                    |   Drift Detector  |  |  Alert Manager  |
                    +-------------------+  +-----------------+
                              |                      |
                    +---------v---------+  +--------v--------+
                    |     Storage       |  |   Channels      |
                    | (SQLite/Memory)   |  | (Slack/Email)   |
                    +-------------------+  +-----------------+
```

## Next Steps

- [Installation Guide](getting-started/installation.md)
- [Quick Start Tutorial](getting-started/quickstart.md)
- [Core Concepts](user-guide/concepts.md)
- [API Reference](api-reference/rest-api.md)

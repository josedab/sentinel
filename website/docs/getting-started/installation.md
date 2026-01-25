---
sidebar_position: 1
title: Installation
description: Install Sentinel using pip with optional extras for your use case.
---

# Installation

Sentinel can be installed using pip with various optional extras depending on your needs.

## Requirements

- Python 3.10 or higher
- pip 21.0 or higher (for PEP 508 support)

## Basic Installation

Install the core Sentinel package:

```bash
pip install sentinel-ml
```

This includes:
- REST API server (FastAPI)
- Python SDK (sync and async clients)
- Drift detection algorithms
- SQLite storage backend

## Installation Options

Choose the extras that match your use case:

### Dashboard Support

```bash
pip install sentinel-ml[dashboard]
```

Includes Streamlit dashboard for visualization.

### Alerting Support

```bash
pip install sentinel-ml[alerts]
```

Includes Slack, email, PagerDuty, and webhook integrations.

### CLI Support

```bash
pip install sentinel-ml[cli]
```

Includes the `sentinel` command-line tool.

### Prometheus Metrics

```bash
pip install sentinel-ml[metrics]
```

Includes Prometheus metrics endpoint.

### MLflow Integration

```bash
pip install sentinel-ml[mlflow]
```

Includes MLflow registry sync and model wrapping.

### Full Installation

```bash
pip install sentinel-ml[all]
```

Includes all optional dependencies.

### Development Installation

```bash
pip install sentinel-ml[dev]
```

Includes testing, linting, and documentation tools.

## Go SDK

For Go applications:

```bash
go get github.com/sentinel-ml/sentinel-go
```

## Docker

Pull the official Docker image:

```bash
docker pull ghcr.io/sentinel-ml/sentinel:latest
```

Or use Docker Compose for a complete stack:

```bash
curl -O https://raw.githubusercontent.com/sentinel-ml/sentinel/main/docker-compose.yml
docker-compose up
```

## Verify Installation

### Python

```python
import sentinel
print(sentinel.__version__)
```

### CLI

```bash
sentinel --version
```

### API Server

```bash
sentinel-api
# Or
python -m sentinel.api.app
```

Then visit http://localhost:8000/docs for the API documentation.

## Next Steps

- [Quickstart](/docs/getting-started/quickstart) - Start monitoring your first model
- [Docker Quickstart](/docs/getting-started/docker-quickstart) - One-command demo setup

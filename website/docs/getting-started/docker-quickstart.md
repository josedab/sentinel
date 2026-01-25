---
sidebar_position: 3
title: Docker Quickstart
description: Get a complete Sentinel stack running with one command.
---

# Docker Quickstart

The fastest way to explore Sentinel is with Docker Compose. This starts a complete stack with demo data pre-loaded.

## Prerequisites

- Docker 20.10+
- Docker Compose 2.0+

## Quick Start

```bash
# Clone the repository
git clone https://github.com/sentinel-ml/sentinel.git
cd sentinel

# Start Sentinel with demo data
docker-compose --profile demo up
```

This starts:

| Service | URL | Description |
|---------|-----|-------------|
| **API** | http://localhost:8000 | REST API with Swagger docs at `/docs` |
| **Dashboard** | http://localhost:8501 | Streamlit visualization dashboard |
| **Demo Data** | - | 3 pre-configured models with simulated drift |

## With Monitoring Stack

Add Prometheus and Grafana:

```bash
docker-compose --profile demo --profile monitoring up
```

This adds:

| Service | URL | Description |
|---------|-----|-------------|
| **Prometheus** | http://localhost:9090 | Metrics collection |
| **Grafana** | http://localhost:3000 | Dashboards (admin/admin) |

## Demo Models

The demo seeds three ML models that simulate realistic drift scenarios:

### 1. Fraud Detection Model

- **Features**: `transaction_amount`, `merchant_category`, `hour_of_day`
- **Drift Scenario**: `transaction_amount` gradually increases (seasonal spending)
- **Status**: Progresses from `no_drift` → `warning` → `critical`

### 2. Churn Prediction Model

- **Features**: `monthly_charges`, `tenure_months`, `contract_type`
- **Drift Scenario**: `monthly_charges` shifts due to pricing changes
- **Status**: Shows `warning` level drift

### 3. Recommendation Ranker

- **Features**: `session_duration`, `items_viewed`, `user_segment`
- **Drift Scenario**: `session_duration` increases (new app features)
- **Status**: Shows gradual drift over time

## Exploring the Dashboard

1. Open http://localhost:8501
2. View the **Overview** page to see all model statuses
3. Click on a model to see detailed drift metrics
4. Check the **Alerts** tab for triggered alerts

## Exploring the API

1. Open http://localhost:8000/docs
2. Try the endpoints:

```bash
# List models
curl http://localhost:8000/models

# Get drift status for a model
curl http://localhost:8000/drift/{model_id}/status

# View Prometheus metrics
curl http://localhost:8000/metrics
```

## Exploring Grafana

1. Open http://localhost:3000
2. Login with `admin` / `admin`
3. Navigate to **Dashboards** → **Sentinel Overview**
4. View:
   - Prediction volume over time
   - Drift scores per feature
   - Alert counts by severity

## Configuration

### Environment Variables

Create a `.env` file to customize:

```bash
# API Configuration
SENTINEL_API_PORT=8000
SENTINEL_API_KEY=your-secret-key

# Drift Thresholds
SENTINEL_DRIFT_WARNING_THRESHOLD=0.1
SENTINEL_DRIFT_CRITICAL_THRESHOLD=0.2

# Alerting (optional)
SENTINEL_SLACK_WEBHOOK_URL=https://hooks.slack.com/...
```

### Docker Compose Profiles

| Profile | Description |
|---------|-------------|
| (default) | API + Dashboard only |
| `demo` | Adds demo data seeding |
| `monitoring` | Adds Prometheus + Grafana |

Combine profiles:

```bash
# All features
docker-compose --profile demo --profile monitoring up

# Just monitoring (no demo data)
docker-compose --profile monitoring up
```

## Stopping the Stack

```bash
docker-compose down

# Remove volumes (clears all data)
docker-compose down -v
```

## Next Steps

- [Quickstart](/docs/getting-started/quickstart) - Learn the Python SDK
- [Core Concepts](/docs/core-concepts/drift-detection) - Understand drift detection
- [Production Deployment](/docs/guides/production-deployment) - Deploy for production

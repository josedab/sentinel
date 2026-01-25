# Sentinel - Real-time ML Monitoring Platform

[![CI](https://github.com/sentinel-ml/sentinel/actions/workflows/ci.yml/badge.svg)](https://github.com/sentinel-ml/sentinel/actions/workflows/ci.yml)
[![codecov](https://codecov.io/gh/sentinel-ml/sentinel/branch/main/graph/badge.svg)](https://codecov.io/gh/sentinel-ml/sentinel)
[![PyPI version](https://badge.fury.io/py/sentinel-ml.svg)](https://badge.fury.io/py/sentinel-ml)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Documentation](https://img.shields.io/badge/docs-mkdocs-blue.svg)](https://sentinel-ml.github.io/sentinel)
[![OpenSSF Scorecard](https://api.securityscorecards.dev/projects/github.com/sentinel-ml/sentinel/badge)](https://securityscorecards.dev/viewer/?uri=github.com/sentinel-ml/sentinel)
[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/sentinel-ml/sentinel)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/sentinel-ml/sentinel/main?labpath=docs%2Ftutorials)

Sentinel is a production-ready framework for detecting data drift, feature drift, and prediction distribution changes in machine learning models.

## Features

- **Drift Detection Algorithms**: KS Test, PSI, JS Divergence, Chi-Square
- **Feature Monitoring**: Per-feature drift tracking with automatic type inference
- **Prediction Monitoring**: Output distribution and probability tracking
- **REST API**: FastAPI-based API with OpenAPI documentation
- **Python SDK**: Sync and async clients with decorators for automatic logging
- **Go SDK**: Native Go client for Kubernetes-native deployments
- **CLI Tool**: Full-featured command-line interface for ops workflows
- **Prometheus Metrics**: Native `/metrics` endpoint for enterprise monitoring
- **MLflow Integration**: Seamless integration with MLflow model registry
- **Alerting**: Email, Slack, PagerDuty, and webhook integrations
- **Dashboard**: Streamlit-based visualization dashboard
- **Storage**: SQLite (MVP) with in-memory option for testing
- **Docker Compose**: One-command quickstart with demo data

## Installation

```bash
# Basic installation
pip install sentinel-ml

# With dashboard support
pip install sentinel-ml[dashboard]

# With alerting support
pip install sentinel-ml[alerts]

# With CLI support
pip install sentinel-ml[cli]

# With MLflow integration
pip install sentinel-ml[mlflow]

# With Prometheus metrics
pip install sentinel-ml[metrics]

# Full installation (including dev tools)
pip install sentinel-ml[all]
```

### Go SDK

```bash
go get github.com/sentinel-ml/sentinel-go
```

## Quick Start

### Docker Compose (Recommended)

The fastest way to get started is with Docker Compose:

```bash
# Start Sentinel with demo data
docker-compose --profile demo up

# With Prometheus + Grafana monitoring
docker-compose --profile demo --profile monitoring up
```

This starts:
- Sentinel API on http://localhost:8000
- Dashboard on http://localhost:8501
- 3 demo models with simulated drift
- Prometheus on http://localhost:9090 (with monitoring profile)
- Grafana on http://localhost:3000 (with monitoring profile)

### Manual Setup

#### 1. Start the API Server

```bash
# Using the CLI
sentinel-api

# Or with Python
python -m sentinel.api.app
```

### 2. Register a Model and Set Reference Data

```python
from sentinel.sdk import SentinelClient
from sentinel.core.models import Feature
from sentinel.core.types import DataType

client = SentinelClient("http://localhost:8000")

# Register your model
model = client.register_model(
    name="my-classifier",
    version="1.0.0",
    features=[
        Feature(name="age", data_type=DataType.NUMERIC),
        Feature(name="income", data_type=DataType.NUMERIC),
        Feature(name="category", data_type=DataType.CATEGORICAL),
    ],
    prediction_type="classification",
)

# Set reference data (from your training/validation set)
client.set_reference_data(
    model_id=model.id,
    feature_statistics={
        "age": {"mean": 35, "std": 12, "min": 18, "max": 80},
        "income": {"mean": 55000, "std": 25000},
        "category": {"categories": ["A", "B", "C"], "counts": [400, 350, 250]},
    },
    n_samples=1000,
)
```

### 3. Log Predictions

```python
# Log individual predictions
client.log_prediction(
    model_id=model.id,
    features={"age": 28, "income": 45000, "category": "A"},
    prediction=1,
    prediction_proba=[0.3, 0.7],
)

# Or use the decorator
from sentinel.sdk import monitor_prediction, set_global_client

set_global_client(client)

@monitor_prediction(model_id=model.id)
def predict(features):
    return my_model.predict(features)
```

### 4. Check Drift Status

```python
# Check drift status
status = client.get_drift_status(model.id)
print(f"Status: {status['status']}")
print(f"Score: {status['overall_score']}")

# Trigger manual drift check
report = client.trigger_drift_check(model.id)
print(f"Drifted features: {report.drifted_features}")
```

### 5. Start the Dashboard

```bash
# Using the CLI
sentinel-dashboard

# Or with Streamlit
streamlit run sentinel/dashboard/app.py
```

## CLI Tool

Sentinel includes a powerful CLI for operational workflows:

```bash
# Initialize configuration
sentinel init --api-url http://localhost:8000

# Check connectivity
sentinel doctor

# List models
sentinel models list

# Get model details
sentinel models get <model-id>

# Check drift status
sentinel drift status <model-id>

# Trigger drift check
sentinel drift check <model-id>

# List alerts
sentinel alerts list --unacknowledged

# Acknowledge an alert
sentinel alerts ack <alert-id>

# View configuration
sentinel config show
```

## Go SDK

For Kubernetes-native deployments or Go applications:

```go
package main

import (
    "context"
    "log"

    sentinel "github.com/sentinel-ml/sentinel-go"
)

func main() {
    client := sentinel.NewClient(
        sentinel.WithBaseURL("http://localhost:8000"),
        sentinel.WithAPIKey("your-api-key"),
    )

    ctx := context.Background()

    // Register a model
    model, err := client.RegisterModel(ctx, sentinel.RegisterModelInput{
        Name:           "my-model",
        PredictionType: "classification",
        Features: []sentinel.FeatureInput{
            {Name: "feature1", DataType: sentinel.DataTypeNumeric},
            {Name: "feature2", DataType: sentinel.DataTypeCategorical},
        },
    })
    if err != nil {
        log.Fatal(err)
    }

    // Log predictions
    _, err = client.LogPrediction(ctx, sentinel.LogPredictionInput{
        ModelID:    model.ID,
        Features:   map[string]interface{}{"feature1": 1.5, "feature2": "A"},
        Prediction: 1,
    })

    // Check drift status
    status, err := client.GetDriftStatus(ctx, model.ID)
    if err != nil && !sentinel.IsNotFound(err) {
        log.Fatal(err)
    }
    log.Printf("Drift status: %s (score: %.4f)", status.OverallStatus, status.OverallScore)
}
```

## Prometheus Metrics

Sentinel exposes Prometheus metrics at `/metrics`:

```bash
curl http://localhost:8000/metrics
```

### Available Metrics

| Metric | Type | Description |
|--------|------|-------------|
| `sentinel_predictions_total` | Counter | Total predictions logged |
| `sentinel_drift_score` | Gauge | Current drift score per feature |
| `sentinel_drift_status` | Gauge | Drift status (0=ok, 1=warning, 2=critical) |
| `sentinel_alerts_total` | Gauge | Total alerts by severity |
| `sentinel_models_total` | Gauge | Total registered models |
| `sentinel_api_requests_total` | Counter | API requests by endpoint |
| `sentinel_api_request_duration_seconds` | Histogram | API request latency |

### Grafana Dashboard

A pre-built Grafana dashboard is included at `deploy/docker/grafana/provisioning/dashboards/sentinel-overview.json`.

## MLflow Integration

Integrate Sentinel with your MLflow workflow:

```python
from sentinel.integrations.mlflow import (
    MLflowIntegration,
    MLflowModelMonitor,
    SentinelMLflowCallback,
    load_monitored_model,
)

# Sync models from MLflow registry to Sentinel
integration = MLflowIntegration(
    mlflow_tracking_uri="http://localhost:5000",
    sentinel_client=sentinel_client,
)
synced_models = integration.sync_models(stage="Production")

# Wrap MLflow model for automatic monitoring
model = load_monitored_model(
    "models:/fraud-detector/Production",
    sentinel_client,
    sample_rate=0.1,  # Track 10% of predictions
)
predictions = model.predict(X)  # Automatically tracked

# Use callback during training
callback = SentinelMLflowCallback(
    sentinel_client=sentinel_client,
    model_name="my-classifier",
)
with mlflow.start_run():
    model.fit(X_train, y_train)
    callback.on_training_end(X_train, y_train, model)  # Sets reference data
```

## Drift Detection Algorithms

### Kolmogorov-Smirnov Test (KS Test)
Best for continuous numeric features. Measures the maximum distance between cumulative distribution functions.

### Population Stability Index (PSI)
Industry standard for credit scoring. Compares binned distributions with interpretable thresholds:
- PSI < 0.1: No significant change
- 0.1 ≤ PSI < 0.2: Moderate change
- PSI ≥ 0.2: Significant change

### Jensen-Shannon Divergence
Symmetric, bounded measure derived from KL divergence. Works for both numeric and categorical data.

### Chi-Square Test
Specifically designed for categorical features. Tests whether observed frequencies differ from expected.

## Configuration

Configure Sentinel using environment variables:

```bash
# API Configuration
export SENTINEL_API_HOST=0.0.0.0
export SENTINEL_API_PORT=8000
export SENTINEL_API_KEY=your-api-key

# Storage
export SENTINEL_STORAGE_SQLITE_PATH=sentinel.db

# Drift Detection
export SENTINEL_DRIFT_WARNING_THRESHOLD=0.1
export SENTINEL_DRIFT_CRITICAL_THRESHOLD=0.2

# Alerting
export SENTINEL_SLACK_WEBHOOK_URL=https://hooks.slack.com/...
export SENTINEL_SMTP_HOST=smtp.gmail.com
```

Or use a configuration file:

```python
from sentinel.core.config import SentinelConfig, set_config

config = SentinelConfig(
    api=APIConfig(host="0.0.0.0", port=8000),
    drift=DriftConfig(
        default_warning_threshold=0.1,
        default_critical_threshold=0.2,
    ),
)
set_config(config)
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/ready` | GET | Readiness check with components |
| `/models` | GET, POST | List/create models |
| `/models/{id}` | GET, PATCH, DELETE | Model operations |
| `/models/{id}/reference` | GET, POST | Reference data |
| `/predictions` | GET, POST | Predictions |
| `/predictions/batch` | POST | Batch predictions |
| `/drift/{model_id}/status` | GET | Current drift status |
| `/drift/{model_id}/check` | POST | Trigger drift check |
| `/drift/{model_id}/history` | GET | Drift report history |
| `/alerts` | GET | List alerts |
| `/alerts/{id}/acknowledge` | POST | Acknowledge alert |

## Error Handling

Sentinel provides a comprehensive exception hierarchy for handling errors gracefully:

```python
from sentinel.exceptions import (
    SentinelError,           # Base exception for all Sentinel errors
    ConfigurationError,      # Configuration problems
    ValidationError,         # Data validation failures
    StorageError,            # Storage operation failures
    ModelNotFoundError,      # Model not found
    ReferenceDataNotFoundError,  # Reference data missing
    DriftDetectionError,     # Drift detection failures
    InsufficientDataError,   # Not enough data for drift detection
    AlertError,              # Alert operation failures
    AlertChannelError,       # Alert channel failures (Slack, PagerDuty, etc.)
    APIError,                # API-related errors
    SDKError,                # SDK client errors
    ConnectionError,         # Cannot connect to API
)

# Example: Handling connection errors
from sentinel.sdk import SentinelClient
from sentinel.exceptions import ConnectionError, ModelNotFoundError

client = SentinelClient("http://localhost:8000")

try:
    model = client.get_model("model-123")
except ConnectionError as e:
    print(f"Cannot connect to Sentinel API: {e}")
except ModelNotFoundError as e:
    print(f"Model not found: {e.model_id}")
except SentinelError as e:
    print(f"Sentinel error: {e}")

# Example: Handling drift detection errors
from sentinel.exceptions import InsufficientDataError, DriftDetectionError

try:
    report = client.trigger_drift_check(model.id)
except InsufficientDataError as e:
    print(f"Need {e.required} samples, have {e.available}")
except DriftDetectionError as e:
    print(f"Drift detection failed: {e}")
```

## Troubleshooting

### Common Issues

#### API Server Won't Start

**Symptom**: `Address already in use` error when starting the API.

**Solution**: Check if another process is using port 8000:
```bash
lsof -i :8000
# Kill the process or use a different port
export SENTINEL_API_PORT=8001
sentinel-api
```

#### Cannot Connect to API

**Symptom**: `ConnectionError: Failed to connect` from the SDK.

**Solutions**:
1. Verify the API is running: `curl http://localhost:8000/health`
2. Check the API URL in your client: `SentinelClient("http://localhost:8000")`
3. Ensure no firewall is blocking the connection

#### Drift Detection Returns "Unknown" Status

**Symptom**: Drift reports show `DriftStatus.UNKNOWN`.

**Causes & Solutions**:
1. **No reference data**: Set reference data before checking drift:
   ```python
   client.set_reference_data(model_id=model.id, ...)
   ```
2. **Insufficient samples**: Log more predictions (default minimum is 100):
   ```python
   # Check current count
   count = client.get_prediction_count(model.id)
   print(f"Current samples: {count}")
   ```
3. **No current predictions**: Ensure predictions are being logged in the time window

#### Alerts Not Being Sent

**Symptom**: Drift is detected but no alerts are received.

**Solutions**:
1. Verify alert channels are configured:
   ```python
   model = client.get_model(model.id)
   print(f"Alert channels: {model.alert_channels}")
   ```
2. Check alert settings:
   ```python
   print(f"Alert on warning: {model.alert_on_warning}")
   print(f"Alert on critical: {model.alert_on_critical}")
   ```
3. Test the alert channel connection:
   ```python
   from sentinel.alerts.slack import SlackChannel
   channel = SlackChannel(webhook_url="...")
   result = await channel.test_connection()
   print(f"Connection OK: {result}")
   ```

#### High Memory Usage

**Symptom**: Application memory grows over time.

**Solutions**:
1. Enable prediction pruning (delete old predictions):
   ```python
   from datetime import datetime, timedelta
   cutoff = datetime.utcnow() - timedelta(days=30)
   deleted = await storage.delete_predictions(model_id, before=cutoff)
   ```
2. Use batch prediction logging instead of individual calls:
   ```python
   client.log_predictions_batch(predictions)  # More efficient
   ```

### Debug Mode

Enable debug logging for more detailed output:

```bash
export SENTINEL_LOG_LEVEL=DEBUG
export SENTINEL_DEBUG=true
sentinel-api
```

Or programmatically:
```python
import logging
logging.getLogger("sentinel").setLevel(logging.DEBUG)
```

## Data Validation

Sentinel validates data at multiple stages to ensure quality drift detection.

### Feature Type Inference

Sentinel automatically infers feature types if not specified:

```python
from sentinel.core.types import DataType

# Automatic inference
feature_values = [1.0, 2.5, 3.7, 4.2]  # -> DataType.NUMERIC
category_values = ["A", "B", "A", "C"]  # -> DataType.CATEGORICAL
bool_values = [True, False, True]       # -> DataType.BOOLEAN

# Explicit type specification (recommended)
Feature(name="age", data_type=DataType.NUMERIC)
Feature(name="category", data_type=DataType.CATEGORICAL)
```

### Prediction Validation

Predictions are validated before storage:

```python
from sentinel.core.models import Prediction
from pydantic import ValidationError

try:
    pred = Prediction(
        model_id="model-123",
        features={"age": 25, "income": 50000},
        prediction=1,
        prediction_proba=[0.3, 0.7],  # Must sum to ~1.0 for classification
    )
except ValidationError as e:
    print(f"Invalid prediction: {e}")

# Feature values should match expected types
pred = Prediction(
    model_id="model-123",
    features={
        "age": 25,           # Numeric: int or float
        "income": 50000.0,   # Numeric: int or float
        "category": "A",     # Categorical: string
    },
    prediction=1,
)
```

### Reference Data Validation

Reference statistics should be comprehensive:

```python
# Numeric features: provide distribution statistics
numeric_stats = {
    "mean": 35.5,
    "std": 10.2,
    "min": 18,
    "max": 80,
    "median": 34,
    "percentiles": {"25": 28, "50": 34, "75": 42}
}

# Categorical features: provide category distribution
categorical_stats = {
    "categories": ["A", "B", "C"],
    "counts": [400, 350, 250],
    "proportions": [0.4, 0.35, 0.25]
}

client.set_reference_data(
    model_id=model.id,
    feature_statistics={
        "age": numeric_stats,
        "category": categorical_stats,
    },
    n_samples=1000,
)
```

### Handling Missing Values

Sentinel handles missing values in feature data:

```python
# Missing values in predictions are allowed but tracked
pred = Prediction(
    model_id="model-123",
    features={
        "age": 25,
        "income": None,     # Missing value
        "category": "A",
    },
    prediction=1,
)

# To exclude missing values from drift detection:
import numpy as np

data = np.array([1.0, 2.0, np.nan, 4.0])
clean_data = data[~np.isnan(data)]  # Remove NaN before analysis
```

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Run with coverage
pytest --cov=sentinel

# Type checking
mypy sentinel

# Linting
ruff check sentinel

# Start demo environment
docker-compose --profile demo up

# Run Go SDK tests
cd sdk/go && go test ./...
```

## License

MIT License

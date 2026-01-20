# CLAUDE.md - Sentinel ML Monitoring Platform

## Project Overview

Sentinel is a real-time ML monitoring platform for detecting data drift, feature drift, and prediction distribution changes in machine learning models. It provides drift detection algorithms, a REST API, Python SDK, alerting system, and a Streamlit dashboard.

## Architecture

```
sentinel/
├── sentinel/                    # Main package
│   ├── core/                    # Core data structures
│   │   ├── models.py            # Pydantic models (Feature, Prediction, DriftReport, etc.)
│   │   ├── types.py             # Enums (DataType, DriftStatus, AlertSeverity)
│   │   └── config.py            # Configuration management
│   │
│   ├── drift/                   # Drift detection algorithms
│   │   ├── base.py              # Abstract detector interface
│   │   ├── ks_test.py           # Kolmogorov-Smirnov test
│   │   ├── psi.py               # Population Stability Index
│   │   ├── js_divergence.py     # Jensen-Shannon divergence
│   │   ├── chi_square.py        # Chi-square test
│   │   └── detector.py          # Unified detector orchestrator
│   │
│   ├── monitor/                 # Monitoring components
│   │   ├── feature_monitor.py   # Per-feature drift tracking
│   │   ├── prediction_monitor.py # Prediction distribution tracking
│   │   ├── data_monitor.py      # Overall orchestration
│   │   └── scheduler.py         # Background monitoring
│   │
│   ├── storage/                 # Storage layer
│   │   ├── base.py              # Abstract storage interface
│   │   ├── sqlite.py            # SQLite implementation
│   │   └── memory.py            # In-memory for testing
│   │
│   ├── api/                     # REST API (FastAPI)
│   │   ├── app.py               # FastAPI application
│   │   ├── dependencies.py      # Dependency injection
│   │   └── routes/              # API endpoints
│   │
│   ├── sdk/                     # Python SDK
│   │   ├── client.py            # Sync client
│   │   ├── async_client.py      # Async client
│   │   └── decorators.py        # @monitor_prediction
│   │
│   ├── alerts/                  # Alerting system
│   │   ├── manager.py           # Alert routing/deduplication
│   │   ├── email.py, slack.py   # Alert channels
│   │   └── pagerduty.py, webhook.py
│   │
│   └── dashboard/               # Streamlit dashboard
│       ├── app.py               # Main app
│       └── components/          # Reusable components
│
├── tests/
│   ├── unit/                    # Unit tests by module
│   ├── integration/             # API and pipeline tests
│   └── property/                # Property-based tests (Hypothesis)
│
├── examples/                    # Usage examples
│   ├── basic_monitoring.py
│   ├── sklearn_integration.py
│   ├── async_monitoring.py
│   ├── alerting_setup.py
│   └── error_handling.py
│
└── docs/                        # MkDocs documentation
```

## Key Components

### Drift Detection

The `UnifiedDriftDetector` in `drift/detector.py` automatically selects the appropriate algorithm based on data type:
- **Numeric**: KS Test, PSI, or JS Divergence
- **Categorical**: Chi-Square or PSI

### Storage

Abstract `Storage` interface with implementations:
- `SQLiteStorage`: Production storage with WAL mode
- `MemoryStorage`: For testing

### Monitoring Flow

1. Register model with features
2. Set reference distribution from training data
3. Log predictions via SDK or API
4. Scheduler runs periodic drift checks
5. Alerts sent when thresholds exceeded

## Common Commands

```bash
# Install all dependencies
make install-dev

# Run linting and type checking
make lint

# Format code
make format

# Run all tests
make test

# Run tests with coverage
make test-cov

# Run only unit tests
make test-unit

# Run only integration tests
make test-integration

# Serve documentation locally
make docs-serve

# Run API server
make run-api

# Run dashboard
make run-dashboard

# Clean build artifacts
make clean
```

## Important Files to Know

- `sentinel/core/models.py`: All Pydantic models
- `sentinel/drift/detector.py`: Main drift detection logic
- `sentinel/monitor/data_monitor.py`: High-level monitoring API
- `sentinel/api/routes/`: API endpoint definitions
- `sentinel/sdk/client.py`: SDK implementation
- `tests/conftest.py`: Shared test fixtures

## Configuration

Environment variables with `SENTINEL_` prefix:
- `SENTINEL_API_HOST`: API host (default: 127.0.0.1)
- `SENTINEL_API_PORT`: API port (default: 8000)
- `SENTINEL_API_KEY`: Optional API key for authentication
- `SENTINEL_STORAGE_SQLITE_PATH`: Database path
- `SENTINEL_DRIFT_WARNING_THRESHOLD`: Warning threshold (default: 0.1)
- `SENTINEL_DRIFT_CRITICAL_THRESHOLD`: Critical threshold (default: 0.2)

## Testing Patterns

```python
# Use fixtures from conftest.py
@pytest.mark.asyncio
async def test_something(sqlite_storage, sample_model_config):
    await sqlite_storage.save_model(sample_model_config)
    # ...

# Reference/current data fixtures available
def test_drift(reference_numeric_data, current_numeric_data_with_drift):
    detector = PSIDetector()
    result = detector.detect(reference, current, "feature")
```

## Type Annotations

The codebase uses strict MyPy settings. Key patterns:
- Use `list[str]` not `List[str]` (modern Python 3.9+ syntax)
- Use `X | None` not `Optional[X]`
- All public functions must have complete type hints
- Use `npt.NDArray[Any]` for numpy arrays

## Dependencies

**Core:** FastAPI, Pydantic v2, aiosqlite, numpy, scipy, pandas
**Dashboard:** Streamlit, Plotly
**Alerts:** aiosmtplib, slack-sdk
**Dev:** pytest, pytest-asyncio, pytest-cov, mypy, ruff, hypothesis, pre-commit

## Code Style

- **Formatting**: Ruff (100 char line length)
- **Linting**: Ruff with extended rules (ANN, S, PTH, PERF)
- **Type Checking**: MyPy strict mode
- **Docstrings**: Google style
- **Commits**: Conventional Commits format

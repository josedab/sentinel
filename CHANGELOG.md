# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

#### Observability & Metrics
- **Prometheus `/metrics` endpoint** for enterprise monitoring integration
  - `sentinel_predictions_total` counter by model
  - `sentinel_drift_score` gauge per feature
  - `sentinel_drift_status` gauge for overall model health
  - `sentinel_alerts_total` gauge by severity
  - `sentinel_models_total` gauge for registered models
  - `sentinel_api_requests_total` counter by endpoint/method/status
  - `sentinel_api_request_duration_seconds` histogram
- Request metrics middleware for automatic API instrumentation
- Background metrics collector with configurable refresh interval

#### CLI Tool
- **`sentinel` CLI** for command-line operations
  - `sentinel init` - Interactive setup wizard
  - `sentinel models list|get|register|delete` - Model management
  - `sentinel drift check|status|history` - Drift monitoring
  - `sentinel alerts list|ack|summary` - Alert management
  - `sentinel config show|get|set` - Configuration management
  - `sentinel doctor` - Connectivity diagnostics
- Rich terminal output with tables and color formatting
- Configuration file support (`~/.sentinel/config.yaml`)

#### Go SDK
- **Official Go SDK** (`github.com/sentinel-ml/sentinel-go`)
  - Full API coverage for models, predictions, drift, and alerts
  - Context support for cancellation and timeouts
  - Built-in retry logic for transient failures
  - Custom error types with helper functions (`IsNotFound`, `IsConflict`)
  - Options pattern for flexible configuration
  - Zero external dependencies (standard library only)
- Comprehensive examples for basic usage, batch predictions, and drift monitoring

#### Docker & Deployment
- **Docker Compose quickstart** with demo environment
  - Pre-configured services for API, dashboard, and demo data
  - Demo data seeder with 3 sample models and synthetic drift
  - Monitoring profile with Prometheus and Grafana
  - Pre-built Grafana dashboard for Sentinel metrics
- Environment variable template (`.env.example`)

#### Integrations
- **MLflow integration** for ML experiment tracking
  - `MLflowIntegration` - Sync models from MLflow registry
  - `MLflowModelMonitor` - Track predictions from deployed models
  - `MLflowModelWrapper` - Auto-tracking pyfunc wrapper
  - `SentinelMLflowCallback` - Training callback for reference data
  - Drift metrics logging to MLflow experiments

#### Kubernetes & Enterprise
- **Kubernetes Operator** with Helm charts
  - Custom Resource Definitions (CRDs) for ModelMonitor
  - Automatic drift detection for K8s-deployed models
  - Helm chart for easy installation
- **Multi-tenant support** with RBAC and quotas
  - Organization and team hierarchies
  - Role-based access control
  - Resource quotas and usage tracking
- **Automated remediation engine**
  - Configurable triggers based on drift thresholds
  - Actions: notifications, model rollback, traffic shifting
  - Remediation history and audit logging

#### LLM/GenAI Observability
- **LLM observability module** for generative AI models
  - Semantic drift detection for embeddings
  - Prompt/response distribution tracking
  - Token usage and latency monitoring
  - Hallucination risk scoring

#### Performance & Analytics
- **Ground truth tracking** for model performance correlation
  - Actual outcome logging and comparison
  - Drift-performance correlation analysis
  - Performance degradation alerts

#### Developer Experience
- GitHub Actions CI/CD workflow with Go SDK testing
- Pre-commit hooks configuration
- Issue and PR templates
- CONTRIBUTING.md guide
- Extended Makefile targets (`demo`, `demo-monitoring`, `go-test`)
- MkDocs documentation for CLI and Go SDK
- `py.typed` markers for type checker support

### Changed
- Updated README with new features documentation
- Enhanced documentation site navigation

## [0.1.0] - 2024-01-15

### Added
- Initial release of Sentinel ML Monitoring Platform
- **Drift Detection Algorithms**
  - Kolmogorov-Smirnov (KS) Test for numeric features
  - Population Stability Index (PSI) for distribution comparison
  - Jensen-Shannon Divergence for symmetric distance measurement
  - Chi-Square Test for categorical features
- **Monitoring Components**
  - Feature monitor for per-feature drift tracking
  - Prediction monitor for output distribution tracking
  - Data monitor for overall orchestration
  - Background scheduler for periodic monitoring
- **REST API** (FastAPI-based)
  - Model registration and management endpoints
  - Prediction logging (single and batch)
  - Drift status and history endpoints
  - Alert management endpoints
  - Health and readiness checks
- **Python SDK**
  - Synchronous client (`SentinelClient`)
  - Asynchronous client (`AsyncSentinelClient`)
  - `@monitor_prediction` decorator for automatic logging
- **Alerting System**
  - Email notifications via SMTP
  - Slack webhook integration
  - PagerDuty integration
  - Generic webhook support
  - Alert deduplication and cooldown
- **Dashboard** (Streamlit-based)
  - Overview page with model status
  - Drift visualization with charts
  - Feature analysis page
  - Alerts management page
- **Storage Layer**
  - SQLite storage with WAL mode
  - In-memory storage for testing
- **Core Infrastructure**
  - Pydantic v2 models for type safety
  - Configuration via environment variables
  - Comprehensive type hints (py.typed)

### Security
- API key authentication support
- Input validation on all endpoints

[Unreleased]: https://github.com/sentinel-ml/sentinel/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/sentinel-ml/sentinel/releases/tag/v0.1.0

# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- GitHub Actions CI/CD workflow
- Pre-commit hooks configuration
- Issue and PR templates
- CONTRIBUTING.md guide
- Makefile for common development tasks
- MkDocs documentation site structure

### Changed
- Updated README with badges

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

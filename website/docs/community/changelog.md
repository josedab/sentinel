---
sidebar_position: 3
title: Changelog
description: Sentinel release history and changelog.
---

# Changelog

All notable changes to Sentinel are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

For the most up-to-date release information, see the [GitHub Releases](https://github.com/sentinel-ml/sentinel/releases) page.

---

## [0.3.0] - 2026-01-15

### Added

- **LLM Observability:** Semantic drift detection for LLM outputs using embedding similarity
- **Multi-tenancy:** Tenant isolation with configurable feature tiers
- **RBAC:** Role-based access control with predefined roles (viewer, operator, admin)
- **Automated Remediation:** Rule-based remediation engine with action templates
- **Compliance:** Audit trail with tamper-evident logging and retention policies
- **Streaming:** Kafka integration for high-throughput prediction ingestion

### Changed

- Upgraded to Pydantic v2 for improved performance
- Improved drift check performance by 40% through parallel feature processing
- Enhanced error messages with actionable suggestions

### Fixed

- Fixed race condition in concurrent reference data updates
- Fixed memory leak in long-running async clients
- Fixed PSI calculation for features with zero-count bins

---

## [0.2.0] - 2025-11-01

### Added

- **Go SDK:** Native Go client for Kubernetes deployments
- **CLI Tool:** Full-featured command-line interface
- **MLflow Integration:** Sync models from MLflow registry
- **Prometheus Metrics:** Native `/metrics` endpoint
- **Grafana Dashboard:** Pre-built dashboard templates
- **Batch API:** High-throughput prediction logging endpoint
- **Alert Deduplication:** Configurable cooldown periods

### Changed

- Renamed `SentinelSDK` to `SentinelClient` for consistency
- Changed default drift thresholds (warning: 0.1, critical: 0.2)
- Improved API error responses with structured error codes

### Deprecated

- `log_predictions()` deprecated in favor of `log_predictions_batch()`

### Fixed

- Fixed timezone handling in drift reports
- Fixed categorical feature handling with unseen categories
- Fixed dashboard crash on models with no predictions

---

## [0.1.0] - 2025-08-15

### Added

- **Core Drift Detection:**
  - Kolmogorov-Smirnov test for numeric features
  - Population Stability Index (PSI)
  - Jensen-Shannon divergence
  - Chi-Square test for categorical features
  - Unified detector with automatic algorithm selection

- **Monitoring:**
  - Feature-level drift tracking
  - Prediction distribution monitoring
  - Reference data management
  - Scheduled drift checks

- **Storage:**
  - SQLite backend with WAL mode
  - In-memory backend for testing
  - Abstract storage interface

- **REST API:**
  - FastAPI-based with OpenAPI documentation
  - Model registration and management
  - Prediction logging
  - Drift status and history endpoints
  - Health and readiness checks

- **Python SDK:**
  - Synchronous client
  - Asynchronous client
  - `@monitor_prediction` decorator
  - `MonitoredModel` wrapper class

- **Alerting:**
  - Slack integration
  - PagerDuty integration
  - Email (SMTP) integration
  - Webhook integration
  - Alert deduplication

- **Dashboard:**
  - Streamlit-based visualization
  - Model overview
  - Drift trend charts
  - Alert management

- **Docker Support:**
  - Docker Compose quickstart
  - Demo profile with sample data

---

## Upgrade Guides

### 0.2.x to 0.3.x

1. **Database Migration:**
   ```bash
   sentinel db migrate
   ```

2. **Configuration Changes:**
   ```bash
   # New required environment variables for multi-tenancy
   export SENTINEL_TENANT_ID=default
   ```

3. **API Changes:**
   - All endpoints now require `X-Tenant-ID` header (or use default tenant)
   - Removed deprecated `log_predictions()` method

### 0.1.x to 0.2.x

1. **SDK Rename:**
   ```python
   # Old
   from sentinel.sdk import SentinelSDK
   client = SentinelSDK(...)

   # New
   from sentinel.sdk import SentinelClient
   client = SentinelClient(...)
   ```

2. **Threshold Changes:**
   - Default warning threshold changed from 0.15 to 0.1
   - Default critical threshold changed from 0.25 to 0.2
   - Update your configurations if you relied on defaults

3. **Batch API:**
   ```python
   # Old (deprecated)
   client.log_predictions(model_id, predictions)

   # New
   client.log_predictions_batch(model_id, predictions)
   ```

---

## Versioning Policy

Sentinel follows [Semantic Versioning](https://semver.org/):

- **MAJOR** (1.0.0): Breaking API changes
- **MINOR** (0.X.0): New features, backward compatible
- **PATCH** (0.0.X): Bug fixes, backward compatible

### Stability Guarantees

- **0.x.x releases:** API may change between minor versions
- **1.x.x releases:** Stable API with deprecation warnings before removal

### Support Policy

| Version | Status | Support Until |
|---------|--------|---------------|
| 0.3.x | Current | Active development |
| 0.2.x | Maintenance | 2026-06-01 |
| 0.1.x | End of Life | No longer supported |

---

## Links

- [GitHub Releases](https://github.com/sentinel-ml/sentinel/releases)
- [Migration Guides](https://github.com/sentinel-ml/sentinel/tree/main/docs/migrations)
- [Roadmap](https://github.com/sentinel-ml/sentinel/projects/1)

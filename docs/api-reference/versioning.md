# API Versioning

This document describes Sentinel's API versioning strategy and compatibility guarantees.

## Version Format

Sentinel follows [Semantic Versioning](https://semver.org/) (SemVer):

```
MAJOR.MINOR.PATCH
```

- **MAJOR**: Breaking changes to the API
- **MINOR**: New features, backward-compatible
- **PATCH**: Bug fixes, backward-compatible

**Current Version:** 0.x.x (pre-1.0, API may change)

---

## Stability Guarantees

### Pre-1.0 (Current)

During the 0.x phase:
- API may change between minor versions
- Breaking changes will be documented in CHANGELOG
- We aim for stability but don't guarantee it
- Migration guides provided for significant changes

### Post-1.0 (Future)

After 1.0 release:
- MAJOR version bump required for breaking changes
- MINOR versions are fully backward-compatible
- Deprecated features supported for at least 2 minor versions
- Security fixes may break compatibility (rare)

---

## API URL Structure

### Current (Pre-1.0)

Endpoints are unversioned:

```
GET  /health
GET  /ready
POST /models
GET  /models/{model_id}
POST /predictions
GET  /drift/{model_id}/status
```

### Future (Post-1.0)

Version prefix will be added:

```
GET  /v1/health
GET  /v1/models
POST /v1/predictions
```

---

## Breaking Change Policy

### What Constitutes a Breaking Change

1. **Removing an endpoint**
2. **Changing response structure** (removing or renaming fields)
3. **Changing request requirements** (new required fields)
4. **Changing authentication/authorization**
5. **Changing error codes or formats**

### What Is NOT a Breaking Change

1. **Adding new endpoints**
2. **Adding optional request fields**
3. **Adding response fields**
4. **Adding new error types**
5. **Performance improvements**
6. **Bug fixes (unless behavior was relied upon)**

---

## Deprecation Process

When features are deprecated:

### 1. Announcement

- CHANGELOG entry with deprecation notice
- API response includes `Deprecation` header
- Documentation updated with warnings

```http
HTTP/1.1 200 OK
Deprecation: true
Sunset: Sat, 1 Jan 2025 00:00:00 GMT
Link: <https://docs.sentinel.io/migration>; rel="deprecation"
```

### 2. Grace Period

- Minimum 2 minor versions or 6 months
- Deprecated features continue to work
- Warnings in logs when deprecated features used

### 3. Removal

- Feature removed in next MAJOR version
- Migration guide provided
- Old behavior no longer supported

---

## SDK Compatibility

### Version Matching

| SDK Version | API Compatibility |
|-------------|-------------------|
| 0.1.x | API 0.1.x |
| 0.2.x | API 0.1.x - 0.2.x |
| 1.0.x | API 1.0.x |
| 1.x.x | API 1.0.x - 1.x.x |

### SDK Version Headers

The SDK sends version information:

```http
POST /predictions
User-Agent: sentinel-python-sdk/0.1.0
X-SDK-Version: 0.1.0
```

The API may warn about outdated SDKs:

```json
{
  "warnings": [
    "SDK version 0.1.0 is outdated. Please upgrade to 0.2.0"
  ]
}
```

---

## Response Format Versioning

### Accept Header

Clients can request specific response formats:

```http
GET /models
Accept: application/json
Accept: application/vnd.sentinel.v1+json
```

### Content Negotiation

The API responds with format version:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-API-Version: 0.1.0
```

---

## Migration Guides

### When Breaking Changes Occur

Each breaking change includes:

1. **What changed** - Clear description
2. **Why it changed** - Rationale
3. **How to migrate** - Step-by-step guide
4. **Code examples** - Before/after snippets

### Example Migration

**0.1.x to 0.2.x: Model registration changes**

Before (0.1.x):
```python
client.register_model(
    name="my-model",
    features={"age": "numeric", "gender": "categorical"}
)
```

After (0.2.x):
```python
from sentinel.core.models import Feature
from sentinel.core.types import DataType

client.register_model(
    name="my-model",
    features=[
        Feature(name="age", data_type=DataType.NUMERIC),
        Feature(name="gender", data_type=DataType.CATEGORICAL),
    ]
)
```

---

## Changelog

All API changes are documented in [CHANGELOG.md](../../CHANGELOG.md).

Format:
```markdown
## [0.2.0] - 2024-02-01

### Added
- New `/models/{id}/clone` endpoint

### Changed
- **BREAKING**: `features` in model registration now requires `Feature` objects

### Deprecated
- `prediction_type` field (use `task_type` instead)

### Removed
- None

### Fixed
- Drift score calculation for empty reference data
```

---

## Feature Flags

Some new features are gated behind flags:

```bash
# Enable experimental features
SENTINEL_EXPERIMENTAL_FEATURES=true

# Enable specific feature
SENTINEL_FEATURE_NEW_DRIFT_ALGORITHM=true
```

Experimental features:
- May change without notice
- Not recommended for production
- Provide feedback to help stabilize

---

## Version Discovery

### Endpoints

```http
GET /version

{
  "version": "0.1.0",
  "api_version": "0.1",
  "python_version": "3.11.0",
  "features": ["drift", "alerting", "dashboard"]
}
```

### OpenAPI Schema

Version included in OpenAPI spec:

```yaml
openapi: 3.1.0
info:
  title: Sentinel ML Monitoring API
  version: 0.1.0
```

Access at `/docs` or `/openapi.json`.

---

## Backward Compatibility Testing

We maintain compatibility tests:

```bash
# Run compatibility tests
pytest tests/compatibility/ -v

# Test against specific API version
API_VERSION=0.1 pytest tests/compatibility/
```

---

## Feedback and Questions

- **Feature requests**: [GitHub Discussions](https://github.com/your-org/sentinel/discussions)
- **API issues**: [GitHub Issues](https://github.com/your-org/sentinel/issues)
- **Security concerns**: See [SECURITY.md](../../SECURITY.md)

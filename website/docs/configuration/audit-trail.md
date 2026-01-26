# Audit Trail Configuration

This reference documents all audit trail configuration options in Sentinel.

## AuditTrail Initialization

```python
from sentinel.compliance import AuditTrail
from sentinel.compliance.audit import AuditConfig

# Basic initialization
audit = AuditTrail(storage=storage)

# Full configuration
config = AuditConfig(
    enabled=True,
    log_predictions=True,
    log_batch_predictions=True,
    include_details=True,
    hash_algorithm="sha256",
    retention_days=365,
    compression_enabled=True,
    encryption_enabled=True,
    encryption_key_id="key-123",
)

audit = AuditTrail(
    storage=storage,
    config=config,
)
```

## Configuration Options

### AuditConfig Class

```python
from sentinel.compliance.audit import AuditConfig

@dataclass
class AuditConfig:
    enabled: bool = True
    log_predictions: bool = False
    log_batch_predictions: bool = True
    include_details: bool = True
    hash_algorithm: str = "sha256"
    retention_days: int = 365
    compression_enabled: bool = False
    encryption_enabled: bool = False
    encryption_key_id: str | None = None
    archive_enabled: bool = False
    archive_after_days: int = 90
    archive_storage: Storage | None = None
    max_detail_size: int = 10000
    batch_size: int = 100
    flush_interval_seconds: int = 5
```

### Configuration Reference

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `enabled` | bool | True | Enable/disable audit logging |
| `log_predictions` | bool | False | Log individual predictions |
| `log_batch_predictions` | bool | True | Log batch prediction operations |
| `include_details` | bool | True | Include full event details |
| `hash_algorithm` | str | "sha256" | Checksum algorithm (sha256, sha384, sha512) |
| `retention_days` | int | 365 | Days to retain events |
| `compression_enabled` | bool | False | Compress event details |
| `encryption_enabled` | bool | False | Encrypt sensitive fields |
| `encryption_key_id` | str | None | KMS key ID for encryption |
| `archive_enabled` | bool | False | Archive old events |
| `archive_after_days` | int | 90 | Days before archiving |
| `archive_storage` | Storage | None | Archive storage backend |
| `max_detail_size` | int | 10000 | Max detail field size (bytes) |
| `batch_size` | int | 100 | Batch size for writes |
| `flush_interval_seconds` | int | 5 | Flush interval for batched writes |

## Event Type Configuration

### Enable/Disable Event Types

```python
from sentinel.compliance.audit import AuditEventType

config = AuditConfig(
    enabled_event_types=[
        # Model events
        AuditEventType.MODEL_REGISTERED,
        AuditEventType.MODEL_UPDATED,
        AuditEventType.MODEL_DELETED,

        # Drift events
        AuditEventType.DRIFT_DETECTED,
        AuditEventType.DRIFT_REPORT_GENERATED,

        # Alert events
        AuditEventType.ALERT_TRIGGERED,
        AuditEventType.ALERT_ACKNOWLEDGED,

        # User events
        AuditEventType.USER_LOGIN,
        AuditEventType.USER_LOGOUT,
    ],
    disabled_event_types=[
        # Disable verbose events
        AuditEventType.PREDICTION_LOGGED,
    ],
)
```

### Event Type Categories

```python
# Log all model events
config = AuditConfig(
    event_categories=["model", "drift", "alert"],
)

# Available categories
# - model: MODEL_*, REFERENCE_*
# - prediction: PREDICTION_*, GROUND_TRUTH_*
# - drift: DRIFT_*
# - alert: ALERT_*
# - remediation: REMEDIATION_*
# - user: USER_*, API_KEY_*
# - system: CONFIG_*, TENANT_*, DATA_*
```

## Severity Configuration

### Minimum Severity Level

```python
from sentinel.compliance.audit import AuditSeverity

config = AuditConfig(
    min_severity=AuditSeverity.INFO,  # Log INFO and above
)

# Severity levels (lowest to highest)
# DEBUG < INFO < WARNING < ERROR < CRITICAL
```

### Severity Routing

```python
config = AuditConfig(
    severity_routing={
        AuditSeverity.CRITICAL: ["primary", "backup"],
        AuditSeverity.ERROR: ["primary", "backup"],
        AuditSeverity.WARNING: ["primary"],
        AuditSeverity.INFO: ["primary"],
        AuditSeverity.DEBUG: [],  # Don't store
    },
)
```

## Checksum Configuration

### Hash Algorithm

```python
config = AuditConfig(
    hash_algorithm="sha256",  # Default
    # Options: sha256, sha384, sha512, blake2b
)
```

### Chain Verification

```python
config = AuditConfig(
    chain_verification=True,  # Enable chain verification
    chain_batch_size=1000,    # Events per verification batch
)
```

## Storage Configuration

### Primary Storage

```python
from sentinel.storage import SQLiteStorage, PostgresStorage

# SQLite storage
storage = SQLiteStorage(
    path="/var/sentinel/audit.db",
    wal_mode=True,
)

# PostgreSQL storage
storage = PostgresStorage(
    host="localhost",
    port=5432,
    database="sentinel_audit",
    user="sentinel",
    password="secret",
    pool_size=10,
)

audit = AuditTrail(storage=storage)
```

### Archive Storage

```python
from sentinel.storage import S3Storage

# Configure archiving
archive = S3Storage(
    bucket="sentinel-audit-archive",
    prefix="audit/",
    region="us-west-2",
)

config = AuditConfig(
    archive_enabled=True,
    archive_after_days=90,
    archive_storage=archive,
    archive_compression="gzip",  # gzip, lz4, zstd
)
```

### Multi-Storage

```python
from sentinel.storage import MultiStorage

# Write to multiple backends
multi_storage = MultiStorage(
    primary=postgres_storage,
    replicas=[
        sqlite_backup,
        s3_archive,
    ],
    write_mode="all",  # all, primary_only, async_replicas
)

audit = AuditTrail(storage=multi_storage)
```

## Retention Configuration

### Time-Based Retention

```python
config = AuditConfig(
    retention_days=365,  # Keep for 1 year
    retention_policy="delete",  # delete, archive, compress
)
```

### Tiered Retention

```python
config = AuditConfig(
    retention_tiers=[
        {
            "days": 30,
            "storage": "hot",
            "compression": False,
        },
        {
            "days": 90,
            "storage": "warm",
            "compression": True,
        },
        {
            "days": 365,
            "storage": "cold",
            "compression": True,
        },
        {
            "days": 2555,  # 7 years
            "storage": "archive",
            "compression": True,
        },
    ],
)
```

### Event-Specific Retention

```python
config = AuditConfig(
    event_retention={
        # Keep security events longer
        AuditEventType.USER_LOGIN: 730,  # 2 years
        AuditEventType.API_KEY_CREATED: 730,
        AuditEventType.API_KEY_REVOKED: 730,

        # Keep compliance events longest
        AuditEventType.MODEL_REGISTERED: 2555,  # 7 years
        AuditEventType.DRIFT_DETECTED: 2555,

        # Shorter retention for verbose events
        AuditEventType.PREDICTION_LOGGED: 30,
    },
)
```

## Encryption Configuration

### Field Encryption

```python
config = AuditConfig(
    encryption_enabled=True,
    encryption_key_id="arn:aws:kms:us-west-2:123456789:key/abc123",
    encrypted_fields=[
        "details.user_email",
        "details.ip_address",
        "actor",
    ],
)
```

### KMS Integration

```python
from sentinel.compliance.audit import KMSEncryption

kms = KMSEncryption(
    provider="aws",  # aws, gcp, azure, vault
    key_id="alias/sentinel-audit",
    region="us-west-2",
)

config = AuditConfig(
    encryption_enabled=True,
    encryption_provider=kms,
)
```

## Performance Configuration

### Batching

```python
config = AuditConfig(
    batch_size=100,              # Events per batch
    flush_interval_seconds=5,    # Max time before flush
    max_pending_events=10000,    # Buffer size
)
```

### Async Writing

```python
config = AuditConfig(
    async_writes=True,
    write_workers=4,
    write_queue_size=10000,
)
```

### Sampling

```python
config = AuditConfig(
    sampling_enabled=True,
    sampling_config={
        # Sample verbose events
        AuditEventType.PREDICTION_LOGGED: 0.01,  # 1%
        AuditEventType.PREDICTION_BATCH_LOGGED: 0.1,  # 10%

        # Log all critical events
        AuditEventType.DRIFT_DETECTED: 1.0,  # 100%
        AuditEventType.ALERT_TRIGGERED: 1.0,
    },
)
```

## Environment Variables

```bash
# Enable/disable audit
SENTINEL_AUDIT_ENABLED=true

# Event configuration
SENTINEL_AUDIT_LOG_PREDICTIONS=false
SENTINEL_AUDIT_LOG_BATCH_PREDICTIONS=true
SENTINEL_AUDIT_INCLUDE_DETAILS=true

# Retention
SENTINEL_AUDIT_RETENTION_DAYS=365

# Checksum
SENTINEL_AUDIT_HASH_ALGORITHM=sha256

# Encryption
SENTINEL_AUDIT_ENCRYPTION_ENABLED=true
SENTINEL_AUDIT_ENCRYPTION_KEY_ID=alias/sentinel-audit

# Performance
SENTINEL_AUDIT_BATCH_SIZE=100
SENTINEL_AUDIT_FLUSH_INTERVAL=5
SENTINEL_AUDIT_ASYNC_WRITES=true

# Archive
SENTINEL_AUDIT_ARCHIVE_ENABLED=true
SENTINEL_AUDIT_ARCHIVE_AFTER_DAYS=90
SENTINEL_AUDIT_ARCHIVE_BUCKET=sentinel-audit-archive
```

## Configuration File

```yaml
# config/audit.yaml

audit:
  enabled: true

  events:
    log_predictions: false
    log_batch_predictions: true
    include_details: true
    min_severity: info

    categories:
      - model
      - drift
      - alert
      - remediation
      - user
      - system

  integrity:
    hash_algorithm: sha256
    chain_verification: true

  retention:
    default_days: 365
    policy: archive
    tiers:
      - days: 30
        storage: hot
      - days: 90
        storage: warm
        compression: true
      - days: 365
        storage: cold
        compression: true

  encryption:
    enabled: true
    provider: aws_kms
    key_id: alias/sentinel-audit
    fields:
      - actor
      - details.ip_address

  storage:
    primary:
      type: postgresql
      host: localhost
      database: sentinel_audit
    archive:
      type: s3
      bucket: sentinel-audit-archive
      compression: gzip

  performance:
    batch_size: 100
    flush_interval_seconds: 5
    async_writes: true
    write_workers: 4
```

## API Configuration

### Configure via API

```http
PATCH /api/v1/admin/config/audit
Content-Type: application/json
Authorization: Bearer <admin-token>

{
  "enabled": true,
  "log_predictions": false,
  "retention_days": 365,
  "encryption_enabled": true
}
```

### Get Current Configuration

```http
GET /api/v1/admin/config/audit
Authorization: Bearer <admin-token>

Response:
{
  "enabled": true,
  "log_predictions": false,
  "log_batch_predictions": true,
  "retention_days": 365,
  "hash_algorithm": "sha256",
  "encryption_enabled": true,
  "archive_enabled": true
}
```

## Compliance-Specific Configurations

### GDPR Configuration

```python
gdpr_config = AuditConfig(
    retention_days=365 * 6,  # 6 years
    encryption_enabled=True,
    encrypted_fields=["actor", "details.user_email", "details.ip_address"],
    include_details=True,
    log_predictions=False,  # Minimize data
)
```

### SOC2 Configuration

```python
soc2_config = AuditConfig(
    retention_days=365 * 7,  # 7 years
    chain_verification=True,
    hash_algorithm="sha256",
    event_categories=["model", "drift", "alert", "user", "system"],
)
```

### HIPAA Configuration

```python
hipaa_config = AuditConfig(
    retention_days=365 * 6,  # 6 years
    encryption_enabled=True,
    encryption_key_id="alias/hipaa-audit",
    include_details=True,
    chain_verification=True,
)
```

## Related Documentation

- [Compliance & Audit Guide](/docs/guides/compliance-audit) - Using audit features
- [Multitenancy](/docs/guides/multitenancy) - Tenant-specific audit
- [Environment Variables](/docs/configuration/environment-variables) - All configuration

---
sidebar_position: 3
title: Storage
description: Configure storage backends for Sentinel.
---

# Storage Configuration

Sentinel supports multiple storage backends for different deployment scenarios.

## SQLite (Default)

Best for development and small deployments.

```bash
export SENTINEL_STORAGE_TYPE=sqlite
export SENTINEL_STORAGE_SQLITE_PATH=sentinel.db
export SENTINEL_STORAGE_SQLITE_WAL_MODE=true
```

### Features

- Zero configuration
- Single file database
- WAL mode for concurrent reads
- Suitable for up to ~100 predictions/second

### Path Configuration

```bash
# Relative path (in working directory)
SENTINEL_STORAGE_SQLITE_PATH=sentinel.db

# Absolute path
SENTINEL_STORAGE_SQLITE_PATH=/var/lib/sentinel/data.db

# In-memory (testing only)
SENTINEL_STORAGE_SQLITE_PATH=:memory:
```

### WAL Mode

Write-Ahead Logging improves concurrent performance:

```bash
SENTINEL_STORAGE_SQLITE_WAL_MODE=true  # Recommended
```

## PostgreSQL

Recommended for production deployments.

```bash
export SENTINEL_STORAGE_TYPE=postgresql
export SENTINEL_DATABASE_URL=postgresql://user:pass@host:5432/sentinel
```

### Connection URL Format

```
postgresql://username:password@host:port/database
```

Examples:

```bash
# Local
SENTINEL_DATABASE_URL=postgresql://sentinel:password@localhost:5432/sentinel

# With SSL
SENTINEL_DATABASE_URL=postgresql://sentinel:password@db.example.com:5432/sentinel?sslmode=require

# AWS RDS
SENTINEL_DATABASE_URL=postgresql://sentinel:password@mydb.xxx.us-east-1.rds.amazonaws.com:5432/sentinel
```

### Connection Pool

```python
from sentinel.core.config import SentinelConfig, StorageConfig

config = SentinelConfig(
    storage=StorageConfig(
        type="postgresql",
        connection_pool_size=20,
        connection_pool_max_overflow=10,
        connection_pool_timeout=30,
    )
)
```

### Database Setup

```sql
-- Create database
CREATE DATABASE sentinel;

-- Create user
CREATE USER sentinel_user WITH ENCRYPTED PASSWORD 'secure_password';
GRANT ALL PRIVILEGES ON DATABASE sentinel TO sentinel_user;

-- Enable extensions (optional)
\c sentinel
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
```

### Migrations

Sentinel auto-creates tables on first run. For manual control:

```bash
# Run migrations
sentinel-migrate upgrade

# Check status
sentinel-migrate status

# Rollback
sentinel-migrate downgrade -1
```

## In-Memory Storage

For testing only:

```python
from sentinel.storage.memory import MemoryStorage

storage = MemoryStorage()
```

## Storage Comparison

| Feature | SQLite | PostgreSQL |
|---------|--------|------------|
| Setup | Zero config | Requires server |
| Concurrency | Limited | High |
| Throughput | ~100/s | ~10000/s |
| Scaling | Single node | Horizontal |
| Backups | File copy | pg_dump |
| Production | Small deployments | Recommended |

## Data Management

### Retention

Configure data retention:

```python
from sentinel.core.config import SentinelConfig, StorageConfig

config = SentinelConfig(
    storage=StorageConfig(
        prediction_retention_days=30,  # Keep predictions for 30 days
        drift_report_retention_days=90,  # Keep reports for 90 days
    )
)
```

### Manual Cleanup

```python
from datetime import datetime, timedelta

# Delete old predictions
cutoff = datetime.utcnow() - timedelta(days=30)
deleted = await storage.delete_predictions(before=cutoff)
print(f"Deleted {deleted} predictions")
```

### Backup

**SQLite:**

```bash
# Simple copy while API is stopped
cp sentinel.db sentinel.db.backup

# Online backup with sqlite3
sqlite3 sentinel.db ".backup sentinel.db.backup"
```

**PostgreSQL:**

```bash
# Full backup
pg_dump sentinel > sentinel_backup.sql

# Compressed
pg_dump sentinel | gzip > sentinel_backup.sql.gz

# Restore
psql sentinel < sentinel_backup.sql
```

## High Availability

### PostgreSQL Replication

```yaml
# docker-compose.yml
services:
  db-primary:
    image: postgres:15
    environment:
      POSTGRES_PASSWORD: password
    command: |
      postgres
      -c wal_level=replica
      -c max_wal_senders=3

  db-replica:
    image: postgres:15
    environment:
      POSTGRES_PASSWORD: password
    command: |
      postgres
      -c hot_standby=on
```

### Connection Pooling

Use PgBouncer for connection pooling:

```ini
# pgbouncer.ini
[databases]
sentinel = host=db-primary port=5432 dbname=sentinel

[pgbouncer]
pool_mode = transaction
max_client_conn = 1000
default_pool_size = 20
```

## Performance Tuning

### SQLite

```python
# Optimize for writes
config = SentinelConfig(
    storage=StorageConfig(
        sqlite_synchronous="NORMAL",  # or "OFF" for max speed
        sqlite_journal_mode="WAL",
        sqlite_cache_size=-64000,  # 64MB cache
    )
)
```

### PostgreSQL

```sql
-- Index optimization
CREATE INDEX idx_predictions_model_time
ON predictions(model_id, created_at DESC);

CREATE INDEX idx_drift_reports_model_time
ON drift_reports(model_id, created_at DESC);

-- Analyze tables
ANALYZE predictions;
ANALYZE drift_reports;
```

## Troubleshooting

### SQLite Locked

```
sqlite3.OperationalError: database is locked
```

Solutions:
1. Enable WAL mode
2. Reduce concurrent writers
3. Increase timeout: `SENTINEL_STORAGE_SQLITE_TIMEOUT=30`

### PostgreSQL Connection Issues

```
Connection refused
```

Check:
1. PostgreSQL is running
2. Connection URL is correct
3. User has permissions
4. Firewall allows connection

### Out of Disk Space

```bash
# Check database size
du -h sentinel.db

# For PostgreSQL
SELECT pg_size_pretty(pg_database_size('sentinel'));
```

Enable retention or increase disk space.

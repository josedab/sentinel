---
sidebar_position: 9
title: Performance & Benchmarks
description: Sentinel performance benchmarks and optimization guidance.
---

# Performance & Benchmarks

Sentinel is designed for high-throughput production ML systems. This page documents performance characteristics and provides guidance for optimizing your deployment.

## TL;DR

| Metric | Value | Conditions |
|--------|-------|------------|
| **Prediction logging** | 10,000+ req/sec | PostgreSQL backend, batch API |
| **Single prediction latency** | < 1ms overhead | Async client |
| **Drift check** | < 100ms | 10,000 samples, 10 features |
| **Memory usage** | ~50MB base | API server |
| **Storage growth** | ~1KB/prediction | With full feature data |

## Prediction Logging Throughput

### Single Prediction API

The `/predictions` endpoint handles individual prediction logging:

| Backend | Requests/sec | p50 Latency | p99 Latency |
|---------|-------------|-------------|-------------|
| SQLite (WAL) | 1,200 | 0.8ms | 3.2ms |
| PostgreSQL | 4,500 | 0.5ms | 2.1ms |
| In-Memory | 15,000 | 0.2ms | 0.8ms |

**Test conditions:** Single API worker, 10 features per prediction, local database.

### Batch Prediction API

The `/predictions/batch` endpoint is optimized for high-throughput scenarios:

| Backend | Predictions/sec | Batch Size | p99 Latency |
|---------|----------------|------------|-------------|
| SQLite (WAL) | 5,000 | 100 | 25ms |
| PostgreSQL | 12,000 | 100 | 18ms |
| PostgreSQL | 18,000 | 500 | 45ms |
| In-Memory | 50,000 | 100 | 8ms |

**Recommendation:** Use batch API for volumes exceeding 100 predictions/second.

### SDK Overhead

The Python SDK adds minimal overhead to your prediction code:

```python
# Measured overhead of @monitor_prediction decorator
# Excludes network time (depends on deployment)

Sync client:  ~0.3ms per prediction (local API)
Async client: ~0.1ms per prediction (local API)
Batch mode:   ~0.01ms per prediction (amortized)
```

**Tip:** Use the async client with batching for latency-sensitive applications.

## Drift Detection Performance

Drift check performance depends on sample size and number of features:

### By Sample Size (10 features)

| Samples | KS Test | PSI | Chi-Square | JS Divergence |
|---------|---------|-----|------------|---------------|
| 1,000 | 8ms | 5ms | 4ms | 6ms |
| 10,000 | 45ms | 25ms | 20ms | 35ms |
| 100,000 | 420ms | 180ms | 150ms | 280ms |
| 1,000,000 | 4.2s | 1.8s | 1.5s | 2.8s |

### By Feature Count (10,000 samples)

| Features | Total Time | Per-Feature |
|----------|------------|-------------|
| 5 | 22ms | 4.4ms |
| 10 | 45ms | 4.5ms |
| 25 | 112ms | 4.5ms |
| 50 | 225ms | 4.5ms |
| 100 | 450ms | 4.5ms |

**Note:** Drift checks run in parallel across features on multi-core systems.

## Memory Usage

### API Server

Base memory footprint by configuration:

| Configuration | Memory |
|---------------|--------|
| Minimal (1 worker) | ~50MB |
| Default (4 workers) | ~150MB |
| With metrics enabled | +20MB |
| Per 1M cached predictions | +500MB |

### SDK Client

```python
# Client memory usage
SentinelClient: ~5MB base
AsyncSentinelClient: ~8MB base
MonitoredModel wrapper: ~1MB additional
```

## Storage Requirements

### Prediction Storage

Each logged prediction requires approximately:

| Component | Size |
|-----------|------|
| Base record | 200 bytes |
| Per feature (numeric) | 20 bytes |
| Per feature (categorical) | 50 bytes avg |
| Prediction probabilities | 50 bytes |
| Metadata (if used) | Variable |

**Example:** Model with 10 features, 1M predictions/day = ~1.2GB/day

### Drift Reports

| Component | Size |
|-----------|------|
| Report header | 500 bytes |
| Per feature result | 200 bytes |
| Historical statistics | 1KB |

**Example:** 10 features, hourly checks = ~5MB/month

## Scaling Recommendations

### Small Scale (< 1,000 predictions/min)

```yaml
# docker-compose.yml
services:
  sentinel-api:
    environment:
      - SENTINEL_API_WORKERS=2
      - SENTINEL_STORAGE_TYPE=sqlite
```

- Single API instance
- SQLite with WAL mode
- Sync SDK client

### Medium Scale (1,000 - 10,000 predictions/min)

```yaml
services:
  sentinel-api:
    environment:
      - SENTINEL_API_WORKERS=4
      - SENTINEL_STORAGE_TYPE=postgresql
    deploy:
      replicas: 2
```

- 2-4 API replicas behind load balancer
- PostgreSQL database
- Async SDK client with batching
- Enable connection pooling

### Large Scale (> 10,000 predictions/min)

```yaml
services:
  sentinel-api:
    environment:
      - SENTINEL_API_WORKERS=8
      - SENTINEL_STORAGE_TYPE=postgresql
      - SENTINEL_BATCH_SIZE=500
    deploy:
      replicas: 4
```

- 4+ API replicas
- PostgreSQL with read replicas
- Kafka/Redis for prediction buffering (optional)
- Dedicated drift computation workers
- Aggressive data retention policies

## Optimization Tips

### 1. Use Batch API

```python
# Instead of individual calls
for pred in predictions:
    client.log_prediction(model_id, pred)  # Slow

# Use batch API
client.log_predictions_batch(model_id, predictions)  # 10x faster
```

### 2. Enable Async Client

```python
# For high-throughput async applications
async with AsyncSentinelClient(base_url) as client:
    tasks = [
        client.log_prediction(model_id, f, p)
        for f, p in zip(features, predictions)
    ]
    await asyncio.gather(*tasks)
```

### 3. Sample High-Volume Models

```python
# Log 10% of predictions for very high volume
import random

if random.random() < 0.1:
    client.log_prediction(model_id, features, prediction)
```

### 4. Configure Data Retention

```python
# Delete predictions older than 30 days
from datetime import datetime, timedelta

cutoff = datetime.utcnow() - timedelta(days=30)
await storage.delete_predictions(model_id, before=cutoff)
```

### 5. Use Connection Pooling

```python
# For PostgreSQL, configure pool size
# In environment variables:
# SENTINEL_STORAGE_POSTGRESQL_POOL_SIZE=20
# SENTINEL_STORAGE_POSTGRESQL_MAX_OVERFLOW=10
```

### 6. Index Optimization (PostgreSQL)

```sql
-- Ensure these indexes exist for query performance
CREATE INDEX idx_predictions_model_time
ON predictions(model_id, created_at DESC);

CREATE INDEX idx_predictions_model_id
ON predictions(model_id);

CREATE INDEX idx_drift_reports_model_time
ON drift_reports(model_id, created_at DESC);
```

## Benchmark Methodology

All benchmarks were conducted with:

- **Hardware:** AWS c5.2xlarge (8 vCPU, 16GB RAM)
- **OS:** Ubuntu 22.04
- **Python:** 3.11
- **PostgreSQL:** 15.x
- **Network:** Same availability zone (< 1ms latency)
- **Tool:** wrk, locust for load testing

### Reproducing Benchmarks

```bash
# Run benchmark suite
cd sentinel
make benchmark

# Or run specific benchmark
python -m pytest tests/benchmarks/ -v --benchmark-only
```

## Monitoring Sentinel Itself

Use Prometheus metrics to monitor Sentinel performance:

```promql
# API request latency (p99)
histogram_quantile(0.99,
  rate(sentinel_api_request_duration_seconds_bucket[5m])
)

# Prediction logging throughput
rate(sentinel_predictions_total[1m])

# Drift check duration
sentinel_drift_check_duration_seconds
```

## Known Limitations

1. **SQLite concurrency:** Limited to ~1,200 writes/sec due to write locking
2. **Large categorical features:** Features with 1000+ categories may slow drift checks
3. **Memory for large batches:** Batches over 10,000 predictions increase memory usage
4. **Single-region:** No built-in multi-region replication (use database-level replication)

## Getting Help

Performance issues?

1. Check [Troubleshooting](/docs/troubleshooting/common-issues)
2. Review [Debugging Guide](/docs/troubleshooting/debugging)
3. Open a [GitHub Discussion](https://github.com/sentinel-ml/sentinel/discussions)

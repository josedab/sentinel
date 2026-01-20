# Performance Tuning Guide

This guide helps you optimize Sentinel for high-performance production deployments.

## Understanding Performance Characteristics

Sentinel's performance is influenced by:

1. **Prediction logging throughput** - How fast predictions can be ingested
2. **Drift detection latency** - Time to compute drift scores
3. **Storage I/O** - Database read/write performance
4. **Memory usage** - In-memory data structures

---

## API Server Optimization

### Worker Configuration

The API server uses Uvicorn with configurable workers:

```bash
# Environment variable
SENTINEL_API_WORKERS=4

# Or command line
uvicorn sentinel.api.app:create_app --workers 4
```

**Recommended workers:** `2 * CPU_CORES + 1`

For a 4-core machine: `2 * 4 + 1 = 9` workers

### Request Handling

Enable keep-alive connections for better throughput:

```python
# In production nginx config
upstream sentinel_api {
    server api:8000;
    keepalive 32;
}
```

### Rate Limiting

Configure rate limits to prevent overload:

```bash
SENTINEL_API_RATE_LIMIT_REQUESTS=1000  # requests per window
SENTINEL_API_RATE_LIMIT_WINDOW_SECONDS=60
```

---

## Batch Prediction Logging

### Single vs Batch Logging

| Method | Throughput | Latency | Use Case |
|--------|------------|---------|----------|
| Single | ~500/sec | 2-5ms | Real-time, low volume |
| Batch | ~10,000/sec | 50-100ms | High volume, async |

### Batch Logging Best Practices

```python
from sentinel.sdk import SentinelClient

client = SentinelClient()

# Collect predictions in batches
batch = []
for prediction in predictions_stream:
    batch.append({
        "model_id": model_id,
        "features": prediction["features"],
        "prediction": prediction["output"],
    })

    # Flush every 1000 predictions
    if len(batch) >= 1000:
        client.log_predictions_batch(batch)
        batch = []

# Don't forget the final batch
if batch:
    client.log_predictions_batch(batch)
```

### Optimal Batch Size

| Prediction Size | Recommended Batch | Memory per Batch |
|-----------------|-------------------|------------------|
| Small (< 1KB) | 1000-2000 | ~2 MB |
| Medium (1-10KB) | 500-1000 | ~5-10 MB |
| Large (> 10KB) | 100-500 | ~5-50 MB |

---

## Drift Detection Optimization

### Sampling Strategy

For high-volume streams, use sampling:

```python
# Configure minimum samples for drift detection
config = SentinelConfig(
    drift=DriftConfig(
        min_samples=100,  # Minimum before checking
    ),
    monitoring=MonitoringConfig(
        max_predictions_in_memory=100000,  # Max to keep
    )
)
```

### Check Interval

Balance freshness vs. computational cost:

```bash
# Check every 5 minutes (default)
SENTINEL_MONITORING_CHECK_INTERVAL_SECONDS=300

# For near-real-time (higher CPU usage)
SENTINEL_MONITORING_CHECK_INTERVAL_SECONDS=60

# For low-priority models (lower resource usage)
SENTINEL_MONITORING_CHECK_INTERVAL_SECONDS=900
```

### Algorithm Selection

Different algorithms have different performance characteristics:

| Algorithm | Complexity | Best For |
|-----------|------------|----------|
| KS Test | O(n log n) | Small-medium datasets |
| PSI | O(n) | Large datasets, binned data |
| JS Divergence | O(n) | Probability distributions |
| Chi-Square | O(k) | Categorical features |

For high-volume numeric features, PSI is fastest.

---

## Database Optimization

### SQLite Performance

SQLite is suitable for moderate workloads. Optimize with:

```bash
# Enable WAL mode (default)
SENTINEL_STORAGE_SQLITE_WAL_MODE=true

# Connection pool size
SENTINEL_STORAGE_CONNECTION_POOL_SIZE=5
```

**SQLite limits:**
- Concurrent writes: ~100/sec (single writer)
- Database size: Up to 281 TB (practical limit ~100 GB)
- Concurrent readers: Unlimited

### Indexing

Sentinel automatically creates indexes for:
- `predictions.model_id`
- `predictions.timestamp`
- `drift_reports.model_id`
- `alerts.model_id`

### Vacuuming

Periodically vacuum the database to reclaim space:

```sql
-- Run manually or via cron
VACUUM;

-- Or incremental vacuum
PRAGMA incremental_vacuum(1000);
```

### Consider PostgreSQL for Scale

For high-write workloads (>1000 writes/sec), consider PostgreSQL:

```bash
SENTINEL_STORAGE_BACKEND=postgresql
SENTINEL_STORAGE_POSTGRESQL_URL=postgresql://user:pass@host:5432/sentinel
```

---

## Memory Management

### Prediction Buffer

Control in-memory prediction storage:

```bash
# Maximum predictions in memory per model
SENTINEL_MONITORING_MAX_PREDICTIONS_IN_MEMORY=100000
```

Memory usage estimate: `predictions * avg_size * 2` (for numpy arrays)

### Reference Data

Reference distributions are kept in memory. For large datasets:

1. **Use sampling** - Store statistics, not full data
2. **Compress features** - Use appropriate bin counts
3. **Lazy loading** - Load only when needed

### Garbage Collection

For long-running processes, consider explicit GC:

```python
import gc

# After processing large batches
gc.collect()
```

---

## Network Optimization

### Connection Pooling

The SDK uses connection pooling. Configure appropriately:

```python
from sentinel.sdk import SentinelClient

# Reuse client instance
client = SentinelClient(
    base_url="http://sentinel-api:8000",
    timeout=30.0,  # Increase for slow networks
)

# Use throughout application lifecycle
# Don't create new clients per request
```

### Compression

Enable response compression:

```python
# API supports gzip compression
# Clients can request with Accept-Encoding: gzip
```

### Async Client for Concurrency

Use async client for concurrent operations:

```python
import asyncio
from sentinel.sdk import AsyncSentinelClient

async def log_predictions(predictions_list):
    async with AsyncSentinelClient() as client:
        tasks = [
            client.log_prediction(**pred)
            for pred in predictions_list
        ]
        await asyncio.gather(*tasks)
```

---

## Monitoring Performance

### Key Metrics to Watch

| Metric | Healthy Range | Action if Exceeded |
|--------|--------------|-------------------|
| API latency (p99) | < 100ms | Scale workers |
| Prediction queue depth | < 10,000 | Increase batch size |
| Memory usage | < 80% | Reduce buffer size |
| Drift check duration | < 5s | Use sampling |

### Profiling

Enable debug mode for profiling:

```bash
SENTINEL_DEBUG=true
SENTINEL_LOG_LEVEL=DEBUG
```

Check logs for timing information:

```
DEBUG - Drift check completed for model-123 in 1.23s (5000 samples)
```

### Benchmarking

Run the included benchmarks:

```bash
# Run drift detector benchmarks
pytest benchmarks/bench_drift_detectors.py -v --benchmark-only

# Run storage benchmarks
pytest benchmarks/bench_storage.py -v --benchmark-only
```

---

## Configuration Summary

### High-Throughput Configuration

```bash
# API
SENTINEL_API_WORKERS=8
SENTINEL_API_RATE_LIMIT_REQUESTS=5000

# Monitoring
SENTINEL_MONITORING_CHECK_INTERVAL_SECONDS=300
SENTINEL_MONITORING_MAX_PREDICTIONS_IN_MEMORY=200000
SENTINEL_MONITORING_BATCH_SIZE=2000

# Storage
SENTINEL_STORAGE_SQLITE_WAL_MODE=true
SENTINEL_STORAGE_CONNECTION_POOL_SIZE=10

# Drift
SENTINEL_DRIFT_MIN_SAMPLES=500
```

### Low-Latency Configuration

```bash
# API
SENTINEL_API_WORKERS=4

# Monitoring
SENTINEL_MONITORING_CHECK_INTERVAL_SECONDS=60
SENTINEL_MONITORING_MAX_PREDICTIONS_IN_MEMORY=50000

# Storage
SENTINEL_STORAGE_CONNECTION_POOL_SIZE=20
```

### Resource-Constrained Configuration

```bash
# API
SENTINEL_API_WORKERS=2

# Monitoring
SENTINEL_MONITORING_CHECK_INTERVAL_SECONDS=600
SENTINEL_MONITORING_MAX_PREDICTIONS_IN_MEMORY=10000
SENTINEL_MONITORING_BATCH_SIZE=500

# Drift
SENTINEL_DRIFT_MIN_SAMPLES=100
```

---

## Troubleshooting Performance Issues

### High API Latency

1. Check worker count vs. CPU cores
2. Review database query times
3. Enable connection pooling
4. Check network latency to storage

### Memory Leaks

1. Monitor memory over time with `top` or `htop`
2. Check prediction buffer size
3. Ensure clients are properly closed
4. Review reference data storage

### Slow Drift Detection

1. Increase `min_samples` threshold
2. Use PSI instead of KS test for large datasets
3. Reduce `max_predictions_in_memory`
4. Consider sampling strategies

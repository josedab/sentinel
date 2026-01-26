# ADR-0006: Async-First Architecture

## Status

Accepted

## Date

2024-02-01

## Context

Sentinel is an ML monitoring platform that must handle high-volume workloads:
- Prediction logging: thousands to millions of predictions per day per model
- Concurrent drift detection across multiple models
- Real-time alert evaluation and notification
- Dashboard queries while monitoring continues

Traditional synchronous I/O would create bottlenecks:
- Database writes block the event loop
- HTTP calls to alert channels (Slack, PagerDuty) add latency
- File operations for reference data loading stall other requests

Python's Global Interpreter Lock (GIL) limits true parallelism for CPU-bound work, but ML monitoring is predominantly I/O-bound, making async an excellent fit.

## Decision

We adopt an **async-first architecture** throughout the codebase:

### Core Patterns

1. **All I/O operations are async**

```python
# Storage operations
async def save_prediction(self, prediction: Prediction) -> Prediction:
    async with self._connection() as conn:
        await conn.execute(INSERT_SQL, prediction.model_dump())
        return prediction

# Alert sending
async def send_alert(self, alert: Alert) -> bool:
    async with aiohttp.ClientSession() as session:
        async with session.post(self.webhook_url, json=alert.model_dump()) as resp:
            return resp.status == 200
```

2. **Async context managers for resource management**

```python
class Storage(ABC):
    async def __aenter__(self) -> "Storage":
        await self.initialize()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.close()

# Usage
async with SQLiteStorage(path="sentinel.db") as storage:
    await storage.save_prediction(prediction)
```

3. **Batch operations for efficiency**

```python
# Bulk insert predictions
async def save_predictions_batch(
    self,
    predictions: list[Prediction],
    batch_size: int = 1000,
) -> int:
    saved = 0
    for batch in chunked(predictions, batch_size):
        await self._execute_many(INSERT_SQL, [p.model_dump() for p in batch])
        saved += len(batch)
    return saved
```

4. **Concurrent execution where appropriate**

```python
# Run drift detection for multiple features concurrently
async def detect_all_features(
    self,
    reference: dict[str, np.ndarray],
    current: dict[str, np.ndarray],
) -> list[DriftResult]:
    tasks = [
        self._detect_feature(name, reference[name], current[name])
        for name in reference.keys()
    ]
    return await asyncio.gather(*tasks)
```

### Async Libraries Used

| Purpose | Library | Why |
|---------|---------|-----|
| SQLite | `aiosqlite` | Async wrapper for sqlite3 |
| PostgreSQL | `asyncpg` | Native async PostgreSQL driver |
| HTTP client | `aiohttp` | Async HTTP for webhooks, APIs |
| SMTP | `aiosmtplib` | Async email sending |
| FastAPI | Built-in | Async request handlers |

### SDK Provides Both Sync and Async

```python
# Async client (recommended for high-volume)
async with AsyncSentinelClient(base_url="...") as client:
    await client.log_prediction(prediction)

# Sync client (convenience wrapper)
client = SentinelClient(base_url="...")
client.log_prediction(prediction)  # Internally runs async in thread
```

## Consequences

### Positive

- **High throughput**: Non-blocking I/O handles many concurrent requests
- **Resource efficiency**: Single process handles thousands of connections
- **Natural fit**: I/O-bound workload matches async strengths
- **Scalability**: Horizontal scaling with multiple workers
- **Modern Python**: Aligns with ecosystem direction (FastAPI, asyncpg, etc.)

### Negative

- **Complexity**: Async code harder to reason about than sync
- **Debugging**: Stack traces can be confusing with coroutines
- **Testing**: Requires pytest-asyncio and async fixtures
- **Sync compatibility**: Must provide sync wrappers for some users
- **Color problem**: Async functions can only be called from async context

### Mitigations

- **Sync SDK wrapper**: `SentinelClient` wraps `AsyncSentinelClient` for sync users
- **Clear documentation**: Examples show both sync and async patterns
- **pytest-asyncio**: Test infrastructure fully supports async
- **Structured logging**: Correlation IDs help trace async operations

## Alternatives Considered

### Synchronous with Threading

**Rejected** because:
- Thread overhead for I/O-bound workload
- GIL contention reduces benefit
- More complex resource management
- Async is more efficient for our workload profile

### Synchronous with Process Pool

**Rejected** because:
- High memory overhead (multiple interpreters)
- IPC complexity for shared state
- Overkill for I/O-bound operations
- Better suited for CPU-bound work

### Mixed Sync/Async

**Rejected** because:
- Inconsistent API surface
- "Color" problem spreads through codebase
- Maintenance burden of two patterns
- Confusing for contributors

### Event-Driven (Celery/RQ)

**Considered for background tasks** because:
- Good for long-running operations
- Built-in retry and scheduling

**Not adopted as primary pattern** because:
- Adds infrastructure dependency (Redis/RabbitMQ)
- Overkill for simple I/O operations
- May add for scheduled monitoring jobs later

## Performance Considerations

### Connection Pooling

```python
class PostgresStorage(Storage):
    def __init__(self, dsn: str, pool_size: int = 10):
        self._pool: asyncpg.Pool | None = None
        self._pool_size = pool_size

    async def initialize(self) -> None:
        self._pool = await asyncpg.create_pool(
            self._dsn,
            min_size=2,
            max_size=self._pool_size,
        )
```

### Semaphores for Rate Limiting

```python
class AlertManager:
    def __init__(self, max_concurrent_sends: int = 10):
        self._semaphore = asyncio.Semaphore(max_concurrent_sends)

    async def send_alert(self, alert: Alert) -> bool:
        async with self._semaphore:
            return await self._channel.send(alert)
```

### Timeouts for External Calls

```python
async def call_webhook(self, url: str, payload: dict) -> bool:
    try:
        async with asyncio.timeout(30):
            async with self._session.post(url, json=payload) as resp:
                return resp.status < 400
    except asyncio.TimeoutError:
        logger.warning(f"Webhook timeout: {url}")
        return False
```

## References

- [Python asyncio documentation](https://docs.python.org/3/library/asyncio.html)
- [FastAPI async/await](https://fastapi.tiangolo.com/async/)
- [aiosqlite](https://aiosqlite.omnilib.dev/)
- [asyncpg](https://magicstack.github.io/asyncpg/)
- [What Color is Your Function?](https://journal.stuffwithstuff.com/2015/02/01/what-color-is-your-function/)

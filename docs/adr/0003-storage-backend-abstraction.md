# ADR-0003: Storage Backend Abstraction

## Status

Accepted

## Date

2024-01-15

## Context

Sentinel needs to persist several types of data:
- Model configurations and metadata
- Reference distributions for drift detection
- Prediction logs (potentially high volume)
- Drift reports and history
- Alert records

Different deployment scenarios have different storage requirements:
- **Development/Testing**: Simple, embedded database
- **Single-node production**: Local file-based storage
- **Distributed production**: Cloud databases or time-series databases

We need a storage architecture that supports multiple backends while maintaining a consistent API.

## Decision

We implement a **Storage Abstraction Layer** with the following components:

### Abstract Base Class

```python
class Storage(ABC):
    @abstractmethod
    async def initialize(self) -> None: ...

    @abstractmethod
    async def close(self) -> None: ...

    # Model operations
    @abstractmethod
    async def save_model(self, model: ModelConfig) -> None: ...

    @abstractmethod
    async def get_model(self, model_id: str) -> ModelConfig | None: ...

    # Prediction operations
    @abstractmethod
    async def save_predictions(self, predictions: list[Prediction]) -> None: ...

    # ... other operations
```

### Initial Implementations

1. **MemoryStorage**: In-memory storage for testing
   - Fast, no external dependencies
   - Data lost on restart
   - Perfect for unit tests and development

2. **SQLiteStorage**: Production-ready local storage
   - WAL mode for concurrent access
   - Automatic schema migrations
   - Suitable for single-node deployments

### Design Principles

1. **Async-first**: All operations are async for non-blocking I/O
2. **Batch operations**: Methods support bulk inserts for performance
3. **Pagination**: List operations support limit/offset pagination
4. **Type safety**: Full type hints with Pydantic model integration

### Configuration

Storage backend is configured via `SentinelConfig`:

```python
config = SentinelConfig(
    storage=StorageConfig(
        backend=StorageBackend.SQLITE,
        sqlite_path="sentinel.db",
        sqlite_wal_mode=True,
        connection_pool_size=5,
    )
)
```

## Consequences

### Positive

- **Flexibility**: Easy to add new storage backends
- **Testability**: In-memory storage enables fast tests
- **Consistency**: Single API regardless of backend
- **Scalability**: Can add distributed backends later

### Negative

- **Abstraction overhead**: Some backend-specific optimizations harder
- **Lowest common denominator**: API limited to features all backends support
- **Maintenance**: Each new backend requires full implementation

## Alternatives Considered

### Direct Database Access

**Rejected** because:
- Tight coupling to specific database
- Hard to test without real database
- Difficult to switch databases later

### ORM (SQLAlchemy)

**Considered but deferred** because:
- Adds significant dependency
- Our data model is relatively simple
- Direct async database access is sufficient for now

*Note: May reconsider if data model complexity grows.*

### Time-Series Database (InfluxDB, TimescaleDB)

**Considered for future implementation** because:
- Better suited for high-volume prediction logging
- Built-in downsampling and retention policies
- Optimized for time-range queries

*Note: Planned as optional advanced storage backend.*

## Implementation Status

*Updated: 2024-05-01*

The following backends have been implemented since this ADR was written:

| Backend | Status | Notes |
|---------|--------|-------|
| MemoryStorage | ✅ Implemented | For testing |
| SQLiteStorage | ✅ Implemented | Default, WAL mode |
| PostgresStorage | ✅ Implemented | Production, asyncpg driver |
| TimescaleStorage | ✅ Implemented | Time-series optimized |
| CacheStorage | ✅ Implemented | Wraps other backends with caching |
| OptimizedStorage | ✅ Implemented | Connection pooling, batch operations |

## Future Extensions

The abstraction supports planned additions:
- ~~PostgreSQL/MySQL for shared deployments~~ *(Implemented)*
- ~~Redis for caching layer~~ *(CacheStorage implemented)*
- ClickHouse for analytics queries
- S3/GCS for large reference datasets

## References

- [Repository Pattern](https://martinfowler.com/eaaCatalog/repository.html)
- [SQLite WAL Mode](https://www.sqlite.org/wal.html)
- [Python Abstract Base Classes](https://docs.python.org/3/library/abc.html)

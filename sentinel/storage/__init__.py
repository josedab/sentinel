"""Storage layer for Sentinel."""

from sentinel.storage.base import Storage
from sentinel.storage.memory import MemoryStorage
from sentinel.storage.sqlite import SQLiteStorage

# Optional PostgreSQL backends (require asyncpg)
try:
    from sentinel.storage.postgres import PostgresStorage
    from sentinel.storage.timescale import TimescaleDBStorage
    from sentinel.storage.optimized import OptimizedPostgresStorage, ReadReplicaStorage
    from sentinel.storage.cache import (
        CacheBackend,
        InMemoryCache,
        QueryCache,
        WriteBuffer,
        CachedStorage,
        cached_query,
        invalidates_cache,
    )
    _POSTGRES_AVAILABLE = True
except ImportError:
    _POSTGRES_AVAILABLE = False

__all__ = [
    "Storage",
    "MemoryStorage",
    "SQLiteStorage",
]

if _POSTGRES_AVAILABLE:
    __all__.extend([
        "PostgresStorage",
        "TimescaleDBStorage",
        "OptimizedPostgresStorage",
        "ReadReplicaStorage",
        "CacheBackend",
        "InMemoryCache",
        "QueryCache",
        "WriteBuffer",
        "CachedStorage",
        "cached_query",
        "invalidates_cache",
    ])

"""Caching layer for storage backends.

This module provides caching functionality to improve query performance:
- In-memory LRU cache with TTL
- Query result caching
- Batch operation buffering
- Cache invalidation strategies
"""

import asyncio
import hashlib
import json
import logging
import time
from abc import ABC, abstractmethod
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Callable, Generic, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


@dataclass
class CacheEntry(Generic[T]):
    """Cache entry with value and metadata."""

    value: T
    created_at: float
    expires_at: float
    access_count: int = 0
    last_accessed: float = field(default_factory=time.time)

    def is_expired(self) -> bool:
        """Check if entry has expired."""
        return time.time() > self.expires_at

    def touch(self) -> None:
        """Update access metadata."""
        self.access_count += 1
        self.last_accessed = time.time()


class CacheBackend(ABC, Generic[T]):
    """Abstract cache backend interface."""

    @abstractmethod
    async def get(self, key: str) -> T | None:
        """Get value from cache."""
        pass

    @abstractmethod
    async def set(self, key: str, value: T, ttl: int | None = None) -> None:
        """Set value in cache with optional TTL."""
        pass

    @abstractmethod
    async def delete(self, key: str) -> bool:
        """Delete key from cache."""
        pass

    @abstractmethod
    async def clear(self) -> None:
        """Clear all cache entries."""
        pass

    @abstractmethod
    async def exists(self, key: str) -> bool:
        """Check if key exists and is not expired."""
        pass


class InMemoryCache(CacheBackend[T]):
    """Thread-safe in-memory LRU cache with TTL support.

    Features:
    - LRU eviction when max_size is reached
    - Per-entry TTL support
    - Automatic expired entry cleanup
    - Thread-safe operations
    """

    def __init__(
        self,
        max_size: int = 10000,
        default_ttl: int = 300,
        cleanup_interval: int = 60,
    ) -> None:
        """Initialize in-memory cache.

        Args:
            max_size: Maximum number of entries.
            default_ttl: Default TTL in seconds.
            cleanup_interval: Interval for cleanup task in seconds.
        """
        self.max_size = max_size
        self.default_ttl = default_ttl
        self.cleanup_interval = cleanup_interval

        self._cache: OrderedDict[str, CacheEntry[T]] = OrderedDict()
        self._lock = asyncio.Lock()
        self._cleanup_task: asyncio.Task[None] | None = None

        # Statistics
        self._hits = 0
        self._misses = 0

    async def start(self) -> None:
        """Start background cleanup task."""
        if self._cleanup_task is None:
            self._cleanup_task = asyncio.create_task(self._cleanup_loop())

    async def stop(self) -> None:
        """Stop background cleanup task."""
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
            self._cleanup_task = None

    async def _cleanup_loop(self) -> None:
        """Background task to clean up expired entries."""
        while True:
            try:
                await asyncio.sleep(self.cleanup_interval)
                await self._cleanup_expired()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Cache cleanup error: {e}")

    async def _cleanup_expired(self) -> None:
        """Remove expired entries from cache."""
        async with self._lock:
            expired_keys = [
                key for key, entry in self._cache.items() if entry.is_expired()
            ]
            for key in expired_keys:
                del self._cache[key]

            if expired_keys:
                logger.debug(f"Cleaned up {len(expired_keys)} expired cache entries")

    async def get(self, key: str) -> T | None:
        """Get value from cache."""
        async with self._lock:
            entry = self._cache.get(key)

            if entry is None:
                self._misses += 1
                return None

            if entry.is_expired():
                del self._cache[key]
                self._misses += 1
                return None

            # Move to end for LRU
            self._cache.move_to_end(key)
            entry.touch()
            self._hits += 1

            return entry.value

    async def set(self, key: str, value: T, ttl: int | None = None) -> None:
        """Set value in cache."""
        ttl = ttl or self.default_ttl
        now = time.time()

        async with self._lock:
            # Evict oldest if at capacity
            while len(self._cache) >= self.max_size:
                self._cache.popitem(last=False)

            self._cache[key] = CacheEntry(
                value=value,
                created_at=now,
                expires_at=now + ttl,
            )
            self._cache.move_to_end(key)

    async def delete(self, key: str) -> bool:
        """Delete key from cache."""
        async with self._lock:
            if key in self._cache:
                del self._cache[key]
                return True
            return False

    async def clear(self) -> None:
        """Clear all cache entries."""
        async with self._lock:
            self._cache.clear()
            self._hits = 0
            self._misses = 0

    async def exists(self, key: str) -> bool:
        """Check if key exists and is not expired."""
        async with self._lock:
            entry = self._cache.get(key)
            if entry is None:
                return False
            if entry.is_expired():
                del self._cache[key]
                return False
            return True

    def get_stats(self) -> dict[str, Any]:
        """Get cache statistics."""
        total = self._hits + self._misses
        hit_rate = self._hits / total if total > 0 else 0.0

        return {
            "size": len(self._cache),
            "max_size": self.max_size,
            "hits": self._hits,
            "misses": self._misses,
            "hit_rate": hit_rate,
        }


class QueryCache:
    """Specialized cache for database query results.

    Provides:
    - Automatic cache key generation from queries
    - Query pattern-based invalidation
    - Model-specific cache namespacing
    """

    def __init__(
        self,
        backend: CacheBackend[Any] | None = None,
        default_ttl: int = 300,
        enabled: bool = True,
    ) -> None:
        """Initialize query cache.

        Args:
            backend: Cache backend to use.
            default_ttl: Default TTL for cached queries.
            enabled: Whether caching is enabled.
        """
        self.backend = backend or InMemoryCache(default_ttl=default_ttl)
        self.default_ttl = default_ttl
        self.enabled = enabled

        # TTL overrides by query pattern
        self._ttl_overrides: dict[str, int] = {}

    def set_ttl(self, pattern: str, ttl: int) -> None:
        """Set TTL for queries matching pattern."""
        self._ttl_overrides[pattern] = ttl

    def _make_key(
        self,
        query: str,
        params: tuple[Any, ...] | None = None,
        namespace: str = "",
    ) -> str:
        """Generate cache key from query and parameters."""
        key_data = {
            "query": query.strip(),
            "params": params or (),
            "namespace": namespace,
        }
        key_str = json.dumps(key_data, sort_keys=True, default=str)
        return hashlib.sha256(key_str.encode()).hexdigest()[:32]

    def _get_ttl(self, query: str) -> int:
        """Get TTL for query, checking pattern overrides."""
        for pattern, ttl in self._ttl_overrides.items():
            if pattern in query:
                return ttl
        return self.default_ttl

    async def get(
        self,
        query: str,
        params: tuple[Any, ...] | None = None,
        namespace: str = "",
    ) -> Any | None:
        """Get cached query result."""
        if not self.enabled:
            return None

        key = self._make_key(query, params, namespace)
        return await self.backend.get(key)

    async def set(
        self,
        query: str,
        result: Any,
        params: tuple[Any, ...] | None = None,
        namespace: str = "",
        ttl: int | None = None,
    ) -> None:
        """Cache query result."""
        if not self.enabled:
            return

        key = self._make_key(query, params, namespace)
        ttl = ttl or self._get_ttl(query)
        await self.backend.set(key, result, ttl)

    async def invalidate(
        self,
        query: str | None = None,
        params: tuple[Any, ...] | None = None,
        namespace: str = "",
    ) -> None:
        """Invalidate cached query result."""
        if query:
            key = self._make_key(query, params, namespace)
            await self.backend.delete(key)
        else:
            await self.backend.clear()

    async def invalidate_namespace(self, namespace: str) -> None:
        """Invalidate all entries in namespace.

        Note: This requires iterating cache which may be expensive.
        Consider using Redis with key patterns for production.
        """
        # For in-memory cache, we need to clear all
        # In production, use Redis with namespace prefixes
        await self.backend.clear()


class WriteBuffer:
    """Buffer for batching write operations.

    Collects writes and flushes them in batches for efficiency.
    """

    def __init__(
        self,
        flush_callback: Callable[[list[dict[str, Any]]], Any],
        max_size: int = 1000,
        flush_interval: float = 1.0,
    ) -> None:
        """Initialize write buffer.

        Args:
            flush_callback: Async function to call with buffered items.
            max_size: Maximum buffer size before auto-flush.
            flush_interval: Maximum time between flushes in seconds.
        """
        self.flush_callback = flush_callback
        self.max_size = max_size
        self.flush_interval = flush_interval

        self._buffer: list[dict[str, Any]] = []
        self._lock = asyncio.Lock()
        self._flush_task: asyncio.Task[None] | None = None
        self._last_flush = time.time()

        # Statistics
        self._total_items = 0
        self._total_flushes = 0

    async def start(self) -> None:
        """Start background flush task."""
        if self._flush_task is None:
            self._flush_task = asyncio.create_task(self._flush_loop())

    async def stop(self) -> None:
        """Stop background flush and flush remaining items."""
        if self._flush_task:
            self._flush_task.cancel()
            try:
                await self._flush_task
            except asyncio.CancelledError:
                pass
            self._flush_task = None

        # Final flush
        await self.flush()

    async def _flush_loop(self) -> None:
        """Background task for periodic flushing."""
        while True:
            try:
                await asyncio.sleep(self.flush_interval)
                if self._buffer and time.time() - self._last_flush >= self.flush_interval:
                    await self.flush()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Flush loop error: {e}")

    async def add(self, item: dict[str, Any]) -> None:
        """Add item to buffer."""
        async with self._lock:
            self._buffer.append(item)
            self._total_items += 1

            if len(self._buffer) >= self.max_size:
                await self._flush_internal()

    async def flush(self) -> None:
        """Flush all buffered items."""
        async with self._lock:
            await self._flush_internal()

    async def _flush_internal(self) -> None:
        """Internal flush without lock."""
        if not self._buffer:
            return

        items = self._buffer.copy()
        self._buffer.clear()

        try:
            await self.flush_callback(items)
            self._total_flushes += 1
            self._last_flush = time.time()
            logger.debug(f"Flushed {len(items)} items to storage")
        except Exception as e:
            # Put items back on failure
            self._buffer = items + self._buffer
            logger.error(f"Flush failed, items returned to buffer: {e}")
            raise

    def get_stats(self) -> dict[str, Any]:
        """Get buffer statistics."""
        return {
            "buffer_size": len(self._buffer),
            "max_size": self.max_size,
            "total_items": self._total_items,
            "total_flushes": self._total_flushes,
        }


class CachedStorage:
    """Mixin for adding caching to storage backends.

    Provides decorators and utilities for caching storage operations.
    """

    def __init__(
        self,
        query_cache: QueryCache | None = None,
        write_buffer: WriteBuffer | None = None,
    ) -> None:
        """Initialize cached storage.

        Args:
            query_cache: Query cache instance.
            write_buffer: Write buffer instance.
        """
        self.query_cache = query_cache or QueryCache()
        self.write_buffer = write_buffer

    async def start_caching(self) -> None:
        """Start caching services."""
        if isinstance(self.query_cache.backend, InMemoryCache):
            await self.query_cache.backend.start()

        if self.write_buffer:
            await self.write_buffer.start()

    async def stop_caching(self) -> None:
        """Stop caching services."""
        if isinstance(self.query_cache.backend, InMemoryCache):
            await self.query_cache.backend.stop()

        if self.write_buffer:
            await self.write_buffer.stop()

    def cache_stats(self) -> dict[str, Any]:
        """Get caching statistics."""
        stats: dict[str, Any] = {}

        if isinstance(self.query_cache.backend, InMemoryCache):
            stats["query_cache"] = self.query_cache.backend.get_stats()

        if self.write_buffer:
            stats["write_buffer"] = self.write_buffer.get_stats()

        return stats


def cached_query(
    ttl: int | None = None,
    namespace: str = "",
    key_params: list[str] | None = None,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Decorator for caching async query methods.

    Args:
        ttl: Cache TTL in seconds.
        namespace: Cache namespace.
        key_params: Parameter names to include in cache key.

    Example:
        @cached_query(ttl=60, namespace="models")
        async def get_model(self, model_id: str) -> Model:
            ...
    """
    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        async def wrapper(self: Any, *args: Any, **kwargs: Any) -> Any:
            # Check if caching is available
            cache = getattr(self, "query_cache", None)
            if cache is None or not cache.enabled:
                return await func(self, *args, **kwargs)

            # Build cache key from function signature
            import inspect
            sig = inspect.signature(func)
            bound = sig.bind(self, *args, **kwargs)
            bound.apply_defaults()

            params_dict = dict(bound.arguments)
            params_dict.pop("self", None)

            if key_params:
                params_dict = {k: v for k, v in params_dict.items() if k in key_params}

            query = f"{func.__module__}.{func.__qualname__}"
            params = tuple(sorted(params_dict.items()))

            # Try cache
            cached = await cache.get(query, params, namespace)
            if cached is not None:
                return cached

            # Execute and cache
            result = await func(self, *args, **kwargs)
            await cache.set(query, result, params, namespace, ttl)

            return result

        return wrapper
    return decorator


def invalidates_cache(
    namespace: str = "",
    patterns: list[str] | None = None,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Decorator to invalidate cache after write operations.

    Args:
        namespace: Cache namespace to invalidate.
        patterns: Query patterns to invalidate.

    Example:
        @invalidates_cache(namespace="models")
        async def save_model(self, model: Model) -> None:
            ...
    """
    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        async def wrapper(self: Any, *args: Any, **kwargs: Any) -> Any:
            result = await func(self, *args, **kwargs)

            # Invalidate cache
            cache = getattr(self, "query_cache", None)
            if cache and cache.enabled:
                if patterns:
                    for pattern in patterns:
                        await cache.invalidate(pattern, namespace=namespace)
                else:
                    await cache.invalidate_namespace(namespace)

            return result

        return wrapper
    return decorator

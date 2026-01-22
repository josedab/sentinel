"""Optimized storage with caching and performance enhancements.

This module provides optimized versions of storage backends with:
- Query result caching
- Write buffering for batch inserts
- Connection pool optimization
- Prepared statement management
"""

import logging
from datetime import datetime, timedelta
from typing import Any

from sentinel.core.models import Alert, DriftReport, ModelConfig, Prediction
from sentinel.storage.cache import (
    CachedStorage,
    InMemoryCache,
    QueryCache,
    WriteBuffer,
    cached_query,
    invalidates_cache,
)
from sentinel.storage.postgres import PostgresStorage

logger = logging.getLogger(__name__)


class OptimizedPostgresStorage(PostgresStorage, CachedStorage):
    """PostgreSQL storage with caching and performance optimizations.

    Extends PostgresStorage with:
    - LRU query cache with TTL
    - Write buffering for high-throughput prediction logging
    - Optimized batch operations
    - Cache invalidation on writes
    """

    def __init__(
        self,
        host: str = "localhost",
        port: int = 5432,
        database: str = "sentinel",
        user: str = "sentinel",
        password: str = "",
        min_connections: int = 5,
        max_connections: int = 20,
        use_timescaledb: bool = False,
        ssl: bool = False,
        # Cache settings
        cache_enabled: bool = True,
        cache_max_size: int = 10000,
        cache_default_ttl: int = 300,
        # Buffer settings
        buffer_enabled: bool = True,
        buffer_max_size: int = 1000,
        buffer_flush_interval: float = 1.0,
    ) -> None:
        """Initialize optimized PostgreSQL storage.

        Args:
            host: Database host.
            port: Database port.
            database: Database name.
            user: Database user.
            password: Database password.
            min_connections: Minimum pool connections.
            max_connections: Maximum pool connections.
            use_timescaledb: Enable TimescaleDB features.
            ssl: Use SSL connection.
            cache_enabled: Enable query caching.
            cache_max_size: Maximum cache entries.
            cache_default_ttl: Default cache TTL in seconds.
            buffer_enabled: Enable write buffering.
            buffer_max_size: Maximum buffer size.
            buffer_flush_interval: Buffer flush interval in seconds.
        """
        PostgresStorage.__init__(
            self,
            host=host,
            port=port,
            database=database,
            user=user,
            password=password,
            min_connections=min_connections,
            max_connections=max_connections,
            use_timescaledb=use_timescaledb,
            ssl=ssl,
        )

        # Initialize caching
        query_cache = QueryCache(
            backend=InMemoryCache(
                max_size=cache_max_size,
                default_ttl=cache_default_ttl,
            ),
            enabled=cache_enabled,
        )

        # Initialize write buffer
        write_buffer = None
        if buffer_enabled:
            write_buffer = WriteBuffer(
                flush_callback=self._flush_predictions,
                max_size=buffer_max_size,
                flush_interval=buffer_flush_interval,
            )

        CachedStorage.__init__(
            self,
            query_cache=query_cache,
            write_buffer=write_buffer,
        )

        # Configure cache TTLs for different query types
        self.query_cache.set_ttl("models", 600)  # 10 minutes for model configs
        self.query_cache.set_ttl("drift_reports", 60)  # 1 minute for drift reports
        self.query_cache.set_ttl("alerts", 30)  # 30 seconds for alerts
        self.query_cache.set_ttl("predictions", 120)  # 2 minutes for predictions

    async def initialize(self) -> None:
        """Initialize storage and start caching services."""
        await super().initialize()
        await self.start_caching()

    async def close(self) -> None:
        """Close storage and stop caching services."""
        await self.stop_caching()
        await super().close()

    # --- Model Operations (cached) ---

    @cached_query(ttl=600, namespace="models", key_params=["model_id"])
    async def get_model(self, model_id: str) -> ModelConfig | None:
        """Get model configuration with caching."""
        return await super().get_model(model_id)

    @cached_query(ttl=600, namespace="models")
    async def list_models(self) -> list[ModelConfig]:
        """List all models with caching."""
        return await super().list_models()

    @invalidates_cache(namespace="models")
    async def save_model(self, model: ModelConfig) -> None:
        """Save model and invalidate cache."""
        await super().save_model(model)

    @invalidates_cache(namespace="models")
    async def delete_model(self, model_id: str) -> bool:
        """Delete model and invalidate cache."""
        return await super().delete_model(model_id)

    # --- Prediction Operations (buffered) ---

    async def save_prediction(self, prediction: Prediction) -> None:
        """Save prediction using write buffer if enabled."""
        if self.write_buffer:
            await self.write_buffer.add(prediction.model_dump())
        else:
            await super().save_prediction(prediction)

    async def _flush_predictions(self, items: list[dict[str, Any]]) -> None:
        """Flush buffered predictions to database."""
        predictions = [Prediction(**item) for item in items]
        await self.save_predictions_batch(predictions)

    async def save_predictions_batch(self, predictions: list[Prediction]) -> None:
        """Optimized batch insert for predictions."""
        if not predictions:
            return

        async with self._acquire() as conn:
            # Use COPY for large batches
            if len(predictions) > 100:
                await self._copy_predictions(conn, predictions)
            else:
                await self._insert_predictions(conn, predictions)

    async def _copy_predictions(
        self,
        conn: Any,
        predictions: list[Prediction],
    ) -> None:
        """Use PostgreSQL COPY for efficient bulk insert."""
        import json
        from io import StringIO

        # Build CSV-like data
        data = StringIO()
        for pred in predictions:
            row = [
                pred.model_id,
                json.dumps(pred.features),
                str(pred.prediction) if pred.prediction is not None else "\\N",
                pred.timestamp.isoformat(),
                json.dumps(pred.metadata) if pred.metadata else "{}",
            ]
            data.write("\t".join(row) + "\n")

        data.seek(0)

        await conn.copy_to_table(
            "predictions",
            source=data,
            columns=["model_id", "features", "prediction", "timestamp", "metadata"],
        )

    async def _insert_predictions(
        self,
        conn: Any,
        predictions: list[Prediction],
    ) -> None:
        """Use prepared statement for batch insert."""
        import json

        await conn.executemany(
            """
            INSERT INTO predictions (model_id, features, prediction, timestamp, metadata)
            VALUES ($1, $2, $3, $4, $5)
            """,
            [
                (
                    pred.model_id,
                    json.dumps(pred.features),
                    str(pred.prediction) if pred.prediction is not None else None,
                    pred.timestamp,
                    json.dumps(pred.metadata) if pred.metadata else None,
                )
                for pred in predictions
            ],
        )

    # --- Drift Report Operations (cached) ---

    @cached_query(ttl=60, namespace="drift", key_params=["model_id"])
    async def get_latest_drift_report(self, model_id: str) -> DriftReport | None:
        """Get latest drift report with caching."""
        return await super().get_latest_drift_report(model_id)

    async def get_drift_reports(
        self,
        model_id: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 100,
    ) -> list[DriftReport]:
        """Get drift reports with optional caching.

        Note: This method has conditional caching based on time range.
        Recent queries are cached, historical queries are not.
        """
        # Only cache if looking at recent data (last hour)
        now = datetime.utcnow()
        is_recent = (
            (start_time is None or now - start_time < timedelta(hours=1))
            and (end_time is None or now - end_time < timedelta(minutes=5))
        )

        if is_recent:
            cache_key = f"drift_reports:{model_id}:{limit}"
            cached = await self.query_cache.get(
                cache_key, namespace="drift"
            )
            if cached:
                return cached

        reports = await super().get_drift_reports(model_id, start_time, end_time, limit)

        if is_recent:
            await self.query_cache.set(
                cache_key, reports, namespace="drift", ttl=60
            )

        return reports

    @invalidates_cache(namespace="drift")
    async def save_drift_report(self, report: DriftReport) -> None:
        """Save drift report and invalidate cache."""
        await super().save_drift_report(report)

    # --- Alert Operations (cached) ---

    @cached_query(ttl=30, namespace="alerts", key_params=["model_id"])
    async def get_active_alerts(self, model_id: str | None = None) -> list[Alert]:
        """Get active alerts with caching."""
        return await super().get_active_alerts(model_id)

    @invalidates_cache(namespace="alerts")
    async def save_alert(self, alert: Alert) -> None:
        """Save alert and invalidate cache."""
        await super().save_alert(alert)

    @invalidates_cache(namespace="alerts")
    async def acknowledge_alert(self, alert_id: str, acknowledged_by: str) -> bool:
        """Acknowledge alert and invalidate cache."""
        return await super().acknowledge_alert(alert_id, acknowledged_by)

    # --- Statistics and Monitoring ---

    async def get_cache_stats(self) -> dict[str, Any]:
        """Get comprehensive cache statistics."""
        return self.cache_stats()

    async def get_performance_stats(self) -> dict[str, Any]:
        """Get storage performance statistics."""
        stats = await self.get_cache_stats()

        # Add pool stats if available
        if self._pool:
            stats["connection_pool"] = {
                "size": self._pool.get_size(),
                "free_size": self._pool.get_idle_size(),
                "min_size": self._pool.get_min_size(),
                "max_size": self._pool.get_max_size(),
            }

        return stats


class ReadReplicaStorage(OptimizedPostgresStorage):
    """Storage with read replica support for scaling reads.

    Automatically routes read queries to replicas while
    writes go to primary.
    """

    def __init__(
        self,
        primary_host: str,
        replica_hosts: list[str],
        port: int = 5432,
        database: str = "sentinel",
        user: str = "sentinel",
        password: str = "",
        **kwargs: Any,
    ) -> None:
        """Initialize read replica storage.

        Args:
            primary_host: Primary database host.
            replica_hosts: List of replica hosts.
            port: Database port.
            database: Database name.
            user: Database user.
            password: Database password.
            **kwargs: Additional arguments.
        """
        super().__init__(
            host=primary_host,
            port=port,
            database=database,
            user=user,
            password=password,
            **kwargs,
        )

        self.primary_host = primary_host
        self.replica_hosts = replica_hosts
        self._replica_pools: list[Any] = []
        self._current_replica = 0

    async def initialize(self) -> None:
        """Initialize primary and replica connections."""
        await super().initialize()

        # Initialize replica pools
        import asyncpg

        for host in self.replica_hosts:
            try:
                pool = await asyncpg.create_pool(
                    host=host,
                    port=self._port,
                    database=self._database,
                    user=self._user,
                    password=self._password,
                    min_size=2,
                    max_size=10,
                )
                self._replica_pools.append(pool)
                logger.info(f"Connected to replica: {host}")
            except Exception as e:
                logger.warning(f"Failed to connect to replica {host}: {e}")

    async def close(self) -> None:
        """Close all connections."""
        for pool in self._replica_pools:
            await pool.close()
        await super().close()

    def _get_replica_pool(self) -> Any:
        """Get next replica pool using round-robin."""
        if not self._replica_pools:
            return self._pool

        pool = self._replica_pools[self._current_replica]
        self._current_replica = (self._current_replica + 1) % len(self._replica_pools)
        return pool

    async def _acquire_read(self) -> Any:
        """Acquire connection for read operations."""
        pool = self._get_replica_pool()
        return pool.acquire()

    # Override read operations to use replicas

    async def get_model(self, model_id: str) -> ModelConfig | None:
        """Get model from replica with caching."""
        # Check cache first
        cache_key = f"get_model:{model_id}"
        cached = await self.query_cache.get(cache_key, namespace="models")
        if cached:
            return cached

        # Use replica for read
        async with self._acquire_read() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM models WHERE model_id = $1",
                model_id,
            )
            if row is None:
                return None

            import json

            model = ModelConfig(
                model_id=row["model_id"],
                name=row["name"],
                features=json.loads(row["features"]),
                created_at=row["created_at"],
                updated_at=row["updated_at"],
                metadata=json.loads(row["metadata"]) if row["metadata"] else None,
            )

            await self.query_cache.set(cache_key, model, namespace="models")
            return model

    async def get_replica_stats(self) -> dict[str, Any]:
        """Get statistics for all replicas."""
        stats = {
            "primary": {
                "host": self.primary_host,
                "pool_size": self._pool.get_size() if self._pool else 0,
            },
            "replicas": [],
        }

        for i, pool in enumerate(self._replica_pools):
            stats["replicas"].append({
                "host": self.replica_hosts[i],
                "pool_size": pool.get_size(),
                "idle_size": pool.get_idle_size(),
            })

        return stats

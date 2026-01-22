"""TimescaleDB extensions for the PostgreSQL storage backend.

This module provides TimescaleDB-specific features:
- Continuous aggregates for real-time analytics
- Compression policies for storage efficiency
- Retention policies for data lifecycle management
- Optimized time-series queries
"""

import logging
from datetime import datetime, timedelta
from typing import Any

from sentinel.storage.postgres import PostgresStorage

logger = logging.getLogger(__name__)


class TimescaleDBStorage(PostgresStorage):
    """PostgreSQL storage with full TimescaleDB support.

    Extends PostgresStorage with:
    - Continuous aggregates for prediction statistics
    - Automated compression policies
    - Data retention policies
    - Optimized time-series analytics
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
        ssl: bool = False,
        compression_after_days: int = 7,
        retention_days: int = 90,
        chunk_time_interval: str = "1 day",
    ) -> None:
        """Initialize TimescaleDB storage.

        Args:
            host: Database host.
            port: Database port.
            database: Database name.
            user: Database user.
            password: Database password.
            min_connections: Minimum pool connections.
            max_connections: Maximum pool connections.
            ssl: Use SSL connection.
            compression_after_days: Compress chunks older than this.
            retention_days: Delete data older than this.
            chunk_time_interval: Time interval for hypertable chunks.
        """
        super().__init__(
            host=host,
            port=port,
            database=database,
            user=user,
            password=password,
            min_connections=min_connections,
            max_connections=max_connections,
            use_timescaledb=True,
            ssl=ssl,
        )
        self.compression_after_days = compression_after_days
        self.retention_days = retention_days
        self.chunk_time_interval = chunk_time_interval

    async def initialize(self) -> None:
        """Initialize TimescaleDB with advanced features."""
        await super().initialize()

        # Set up continuous aggregates
        await self._setup_continuous_aggregates()

        # Set up compression policies
        await self._setup_compression_policies()

        # Set up retention policies
        await self._setup_retention_policies()

    async def _setup_continuous_aggregates(self) -> None:
        """Create continuous aggregates for analytics."""
        async with self._acquire() as conn:
            # Hourly prediction statistics aggregate
            try:
                await conn.execute("""
                    CREATE MATERIALIZED VIEW IF NOT EXISTS prediction_stats_hourly
                    WITH (timescaledb.continuous) AS
                    SELECT
                        model_id,
                        time_bucket('1 hour', timestamp) AS bucket,
                        COUNT(*) AS prediction_count,
                        COUNT(DISTINCT (features->>'user_id')) AS unique_users
                    FROM predictions
                    GROUP BY model_id, bucket
                    WITH NO DATA;
                """)

                # Set up refresh policy
                await conn.execute("""
                    SELECT add_continuous_aggregate_policy(
                        'prediction_stats_hourly',
                        start_offset => INTERVAL '3 hours',
                        end_offset => INTERVAL '1 hour',
                        schedule_interval => INTERVAL '1 hour',
                        if_not_exists => TRUE
                    );
                """)
                logger.info("Created hourly prediction statistics aggregate")
            except Exception as e:
                logger.warning(f"Could not create hourly aggregate: {e}")

            # Daily drift summary aggregate
            try:
                await conn.execute("""
                    CREATE MATERIALIZED VIEW IF NOT EXISTS drift_stats_daily
                    WITH (timescaledb.continuous) AS
                    SELECT
                        model_id,
                        time_bucket('1 day', timestamp) AS bucket,
                        COUNT(*) AS report_count,
                        AVG(overall_score) AS avg_drift_score,
                        MAX(overall_score) AS max_drift_score,
                        COUNT(*) FILTER (WHERE overall_status = 'critical') AS critical_count,
                        COUNT(*) FILTER (WHERE overall_status = 'warning') AS warning_count
                    FROM drift_reports
                    GROUP BY model_id, bucket
                    WITH NO DATA;
                """)

                await conn.execute("""
                    SELECT add_continuous_aggregate_policy(
                        'drift_stats_daily',
                        start_offset => INTERVAL '3 days',
                        end_offset => INTERVAL '1 day',
                        schedule_interval => INTERVAL '1 day',
                        if_not_exists => TRUE
                    );
                """)
                logger.info("Created daily drift statistics aggregate")
            except Exception as e:
                logger.warning(f"Could not create daily drift aggregate: {e}")

            # Alert summary aggregate
            try:
                await conn.execute("""
                    CREATE MATERIALIZED VIEW IF NOT EXISTS alert_stats_daily
                    WITH (timescaledb.continuous) AS
                    SELECT
                        model_id,
                        time_bucket('1 day', timestamp) AS bucket,
                        severity,
                        COUNT(*) AS alert_count,
                        COUNT(*) FILTER (WHERE acknowledged) AS acknowledged_count
                    FROM alerts
                    GROUP BY model_id, bucket, severity
                    WITH NO DATA;
                """)

                await conn.execute("""
                    SELECT add_continuous_aggregate_policy(
                        'alert_stats_daily',
                        start_offset => INTERVAL '3 days',
                        end_offset => INTERVAL '1 day',
                        schedule_interval => INTERVAL '1 day',
                        if_not_exists => TRUE
                    );
                """)
                logger.info("Created daily alert statistics aggregate")
            except Exception as e:
                logger.warning(f"Could not create alert aggregate: {e}")

    async def _setup_compression_policies(self) -> None:
        """Set up automated compression for older data."""
        async with self._acquire() as conn:
            tables = ["predictions", "drift_reports", "alerts"]

            for table in tables:
                try:
                    # Enable compression on the table
                    await conn.execute(f"""
                        ALTER TABLE {table} SET (
                            timescaledb.compress,
                            timescaledb.compress_segmentby = 'model_id'
                        );
                    """)

                    # Add compression policy
                    await conn.execute(f"""
                        SELECT add_compression_policy(
                            '{table}',
                            INTERVAL '{self.compression_after_days} days',
                            if_not_exists => TRUE
                        );
                    """)
                    logger.info(f"Enabled compression for {table}")
                except Exception as e:
                    logger.warning(f"Could not enable compression for {table}: {e}")

    async def _setup_retention_policies(self) -> None:
        """Set up automated data retention policies."""
        async with self._acquire() as conn:
            tables = ["predictions", "drift_reports", "alerts"]

            for table in tables:
                try:
                    await conn.execute(f"""
                        SELECT add_retention_policy(
                            '{table}',
                            INTERVAL '{self.retention_days} days',
                            if_not_exists => TRUE
                        );
                    """)
                    logger.info(f"Enabled {self.retention_days}-day retention for {table}")
                except Exception as e:
                    logger.warning(f"Could not set retention policy for {table}: {e}")

    # --- Analytics Queries ---

    async def get_prediction_stats_hourly(
        self,
        model_id: str,
        start_time: datetime,
        end_time: datetime,
    ) -> list[dict[str, Any]]:
        """Get hourly prediction statistics.

        Args:
            model_id: Model identifier.
            start_time: Start of time range.
            end_time: End of time range.

        Returns:
            List of hourly statistics dictionaries.
        """
        async with self._acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT
                    bucket,
                    prediction_count,
                    unique_users
                FROM prediction_stats_hourly
                WHERE model_id = $1
                  AND bucket >= $2
                  AND bucket < $3
                ORDER BY bucket
                """,
                model_id, start_time, end_time
            )
            return [dict(row) for row in rows]

    async def get_drift_stats_daily(
        self,
        model_id: str,
        start_time: datetime,
        end_time: datetime,
    ) -> list[dict[str, Any]]:
        """Get daily drift statistics.

        Args:
            model_id: Model identifier.
            start_time: Start of time range.
            end_time: End of time range.

        Returns:
            List of daily drift statistics.
        """
        async with self._acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT
                    bucket,
                    report_count,
                    avg_drift_score,
                    max_drift_score,
                    critical_count,
                    warning_count
                FROM drift_stats_daily
                WHERE model_id = $1
                  AND bucket >= $2
                  AND bucket < $3
                ORDER BY bucket
                """,
                model_id, start_time, end_time
            )
            return [dict(row) for row in rows]

    async def get_alert_stats_daily(
        self,
        model_id: str,
        start_time: datetime,
        end_time: datetime,
    ) -> list[dict[str, Any]]:
        """Get daily alert statistics.

        Args:
            model_id: Model identifier.
            start_time: Start of time range.
            end_time: End of time range.

        Returns:
            List of daily alert statistics.
        """
        async with self._acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT
                    bucket,
                    severity,
                    alert_count,
                    acknowledged_count
                FROM alert_stats_daily
                WHERE model_id = $1
                  AND bucket >= $2
                  AND bucket < $3
                ORDER BY bucket, severity
                """,
                model_id, start_time, end_time
            )
            return [dict(row) for row in rows]

    async def get_model_health_summary(
        self,
        model_id: str,
        days: int = 7,
    ) -> dict[str, Any]:
        """Get comprehensive health summary for a model.

        Args:
            model_id: Model identifier.
            days: Number of days to summarize.

        Returns:
            Health summary dictionary.
        """
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(days=days)

        async with self._acquire() as conn:
            # Prediction volume
            prediction_stats = await conn.fetchrow(
                """
                SELECT
                    COUNT(*) as total_predictions,
                    COUNT(*) / $3 as avg_daily_predictions
                FROM predictions
                WHERE model_id = $1
                  AND timestamp >= $2
                """,
                model_id, start_time, days
            )

            # Drift summary
            drift_stats = await conn.fetchrow(
                """
                SELECT
                    COUNT(*) as total_reports,
                    AVG(overall_score) as avg_drift_score,
                    MAX(overall_score) as max_drift_score,
                    COUNT(*) FILTER (WHERE overall_status = 'critical') as critical_count,
                    COUNT(*) FILTER (WHERE overall_status = 'warning') as warning_count,
                    COUNT(*) FILTER (WHERE overall_status = 'no_drift') as healthy_count
                FROM drift_reports
                WHERE model_id = $1
                  AND timestamp >= $2
                """,
                model_id, start_time
            )

            # Alert summary
            alert_stats = await conn.fetchrow(
                """
                SELECT
                    COUNT(*) as total_alerts,
                    COUNT(*) FILTER (WHERE severity = 'critical') as critical_alerts,
                    COUNT(*) FILTER (WHERE severity = 'warning') as warning_alerts,
                    COUNT(*) FILTER (WHERE acknowledged) as acknowledged_count
                FROM alerts
                WHERE model_id = $1
                  AND timestamp >= $2
                """,
                model_id, start_time
            )

            # Latest drift status
            latest_drift = await conn.fetchrow(
                """
                SELECT overall_status, overall_score, timestamp
                FROM drift_reports
                WHERE model_id = $1
                ORDER BY timestamp DESC
                LIMIT 1
                """,
                model_id
            )

            return {
                "model_id": model_id,
                "period_days": days,
                "predictions": {
                    "total": prediction_stats["total_predictions"] or 0,
                    "avg_daily": float(prediction_stats["avg_daily_predictions"] or 0),
                },
                "drift": {
                    "total_reports": drift_stats["total_reports"] or 0,
                    "avg_score": float(drift_stats["avg_drift_score"] or 0),
                    "max_score": float(drift_stats["max_drift_score"] or 0),
                    "critical_count": drift_stats["critical_count"] or 0,
                    "warning_count": drift_stats["warning_count"] or 0,
                    "healthy_count": drift_stats["healthy_count"] or 0,
                },
                "alerts": {
                    "total": alert_stats["total_alerts"] or 0,
                    "critical": alert_stats["critical_alerts"] or 0,
                    "warning": alert_stats["warning_alerts"] or 0,
                    "acknowledged": alert_stats["acknowledged_count"] or 0,
                },
                "current_status": {
                    "status": latest_drift["overall_status"] if latest_drift else "unknown",
                    "score": float(latest_drift["overall_score"]) if latest_drift else 0,
                    "last_check": latest_drift["timestamp"].isoformat() if latest_drift else None,
                },
            }

    async def get_storage_stats(self) -> dict[str, Any]:
        """Get storage statistics for TimescaleDB.

        Returns:
            Storage statistics including compression ratios.
        """
        async with self._acquire() as conn:
            # Get hypertable sizes
            try:
                rows = await conn.fetch("""
                    SELECT
                        hypertable_name,
                        pg_size_pretty(total_bytes) as total_size,
                        pg_size_pretty(compressed_total_bytes) as compressed_size,
                        CASE
                            WHEN total_bytes > 0
                            THEN ROUND(100.0 * compressed_total_bytes / total_bytes, 1)
                            ELSE 0
                        END as compression_ratio
                    FROM timescaledb_information.hypertable_sizes
                    ORDER BY total_bytes DESC
                """)

                return {
                    "tables": [dict(row) for row in rows],
                    "total_hypertables": len(rows),
                }
            except Exception as e:
                logger.warning(f"Could not get storage stats: {e}")
                return {"error": str(e)}

    async def manually_compress_chunks(
        self,
        table_name: str,
        older_than: timedelta,
    ) -> int:
        """Manually compress chunks older than specified time.

        Args:
            table_name: Name of the hypertable.
            older_than: Compress chunks older than this.

        Returns:
            Number of chunks compressed.
        """
        cutoff = datetime.utcnow() - older_than
        async with self._acquire() as conn:
            result = await conn.fetchval(
                f"""
                SELECT compress_chunk(c.chunk_schema || '.' || c.chunk_name)
                FROM timescaledb_information.chunks c
                WHERE c.hypertable_name = $1
                  AND c.range_end < $2
                  AND NOT c.is_compressed
                """,
                table_name, cutoff
            )
            return result or 0

    async def refresh_continuous_aggregates(self) -> None:
        """Manually refresh all continuous aggregates."""
        aggregates = [
            "prediction_stats_hourly",
            "drift_stats_daily",
            "alert_stats_daily",
        ]

        async with self._acquire() as conn:
            for agg in aggregates:
                try:
                    await conn.execute(f"""
                        CALL refresh_continuous_aggregate(
                            '{agg}',
                            NOW() - INTERVAL '7 days',
                            NOW()
                        );
                    """)
                    logger.info(f"Refreshed {agg}")
                except Exception as e:
                    logger.warning(f"Could not refresh {agg}: {e}")

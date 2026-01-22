"""PostgreSQL storage backend for Sentinel.

This module provides a production-grade PostgreSQL storage backend
with support for connection pooling, async operations, and optional
TimescaleDB integration for time-series optimization.
"""

import json
import logging
from datetime import datetime, timedelta
from typing import Any
from contextlib import asynccontextmanager

from sentinel.core.models import (
    Alert,
    DriftReport,
    DriftResult,
    Feature,
    ModelConfig,
    Prediction,
    ReferenceDataset,
)
from sentinel.core.types import AlertSeverity, DataType, DriftStatus
from sentinel.exceptions import StorageError
from sentinel.storage.base import Storage

logger = logging.getLogger(__name__)


class PostgresStorage(Storage):
    """PostgreSQL-based storage backend using asyncpg.

    Features:
    - Connection pooling for high concurrency
    - Async operations throughout
    - JSON/JSONB support for flexible schema
    - Optional TimescaleDB integration
    - Prepared statements for performance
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
    ) -> None:
        """Initialize PostgreSQL storage.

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
        """
        self.host = host
        self.port = port
        self.database = database
        self.user = user
        self.password = password
        self.min_connections = min_connections
        self.max_connections = max_connections
        self.use_timescaledb = use_timescaledb
        self.ssl = ssl

        self._pool: Any = None

    async def initialize(self) -> None:
        """Initialize database connection pool and create tables."""
        try:
            import asyncpg
        except ImportError:
            raise ImportError(
                "asyncpg is required for PostgreSQL storage. "
                "Install with: pip install asyncpg"
            )

        ssl_context = None
        if self.ssl:
            import ssl
            ssl_context = ssl.create_default_context()

        self._pool = await asyncpg.create_pool(
            host=self.host,
            port=self.port,
            database=self.database,
            user=self.user,
            password=self.password,
            min_size=self.min_connections,
            max_size=self.max_connections,
            ssl=ssl_context,
        )

        await self._create_tables()

        if self.use_timescaledb:
            await self._setup_timescaledb()

        logger.info(
            f"PostgreSQL storage initialized: {self.host}:{self.port}/{self.database}"
        )

    async def close(self) -> None:
        """Close connection pool."""
        if self._pool:
            await self._pool.close()
            self._pool = None

    @asynccontextmanager
    async def _acquire(self):
        """Acquire a connection from the pool."""
        if self._pool is None:
            raise StorageError("Database not initialized. Call initialize() first.")
        async with self._pool.acquire() as conn:
            yield conn

    async def _create_tables(self) -> None:
        """Create database tables."""
        async with self._acquire() as conn:
            await conn.execute("""
                -- Models table
                CREATE TABLE IF NOT EXISTS models (
                    id TEXT PRIMARY KEY,
                    name TEXT UNIQUE NOT NULL,
                    version TEXT NOT NULL,
                    description TEXT,
                    features JSONB NOT NULL DEFAULT '[]',
                    prediction_type TEXT NOT NULL DEFAULT 'classification',
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    drift_check_interval_minutes INTEGER NOT NULL DEFAULT 60,
                    min_samples_for_drift INTEGER NOT NULL DEFAULT 100,
                    warning_threshold REAL NOT NULL DEFAULT 0.1,
                    critical_threshold REAL NOT NULL DEFAULT 0.2,
                    alert_on_warning BOOLEAN NOT NULL DEFAULT TRUE,
                    alert_on_critical BOOLEAN NOT NULL DEFAULT TRUE,
                    alert_channels JSONB NOT NULL DEFAULT '[]',
                    metadata JSONB NOT NULL DEFAULT '{}'
                );

                CREATE INDEX IF NOT EXISTS idx_models_name ON models(name);
                CREATE INDEX IF NOT EXISTS idx_models_created_at ON models(created_at DESC);

                -- Predictions table
                CREATE TABLE IF NOT EXISTS predictions (
                    id TEXT PRIMARY KEY,
                    model_id TEXT NOT NULL REFERENCES models(id) ON DELETE CASCADE,
                    timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    features JSONB NOT NULL,
                    prediction JSONB NOT NULL,
                    prediction_proba JSONB,
                    actual JSONB,
                    metadata JSONB NOT NULL DEFAULT '{}'
                );

                CREATE INDEX IF NOT EXISTS idx_predictions_model_time
                    ON predictions(model_id, timestamp DESC);
                CREATE INDEX IF NOT EXISTS idx_predictions_timestamp
                    ON predictions(timestamp DESC);

                -- Reference datasets table
                CREATE TABLE IF NOT EXISTS reference_datasets (
                    id TEXT PRIMARY KEY,
                    model_id TEXT NOT NULL REFERENCES models(id) ON DELETE CASCADE,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    n_samples INTEGER NOT NULL,
                    feature_statistics JSONB NOT NULL,
                    prediction_statistics JSONB,
                    metadata JSONB NOT NULL DEFAULT '{}'
                );

                CREATE INDEX IF NOT EXISTS idx_reference_model_time
                    ON reference_datasets(model_id, created_at DESC);

                -- Drift reports table
                CREATE TABLE IF NOT EXISTS drift_reports (
                    id TEXT PRIMARY KEY,
                    model_id TEXT NOT NULL REFERENCES models(id) ON DELETE CASCADE,
                    timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    reference_start TIMESTAMPTZ NOT NULL,
                    reference_end TIMESTAMPTZ NOT NULL,
                    current_start TIMESTAMPTZ NOT NULL,
                    current_end TIMESTAMPTZ NOT NULL,
                    n_reference INTEGER NOT NULL,
                    n_current INTEGER NOT NULL,
                    feature_results JSONB NOT NULL DEFAULT '[]',
                    prediction_result JSONB,
                    overall_status TEXT NOT NULL,
                    overall_score REAL NOT NULL,
                    metadata JSONB NOT NULL DEFAULT '{}'
                );

                CREATE INDEX IF NOT EXISTS idx_drift_reports_model_time
                    ON drift_reports(model_id, timestamp DESC);
                CREATE INDEX IF NOT EXISTS idx_drift_reports_status
                    ON drift_reports(overall_status, timestamp DESC);

                -- Alerts table
                CREATE TABLE IF NOT EXISTS alerts (
                    id TEXT PRIMARY KEY,
                    model_id TEXT NOT NULL REFERENCES models(id) ON DELETE CASCADE,
                    timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    severity TEXT NOT NULL,
                    title TEXT NOT NULL,
                    message TEXT NOT NULL,
                    drift_report_id TEXT REFERENCES drift_reports(id),
                    acknowledged BOOLEAN NOT NULL DEFAULT FALSE,
                    acknowledged_at TIMESTAMPTZ,
                    acknowledged_by TEXT,
                    metadata JSONB NOT NULL DEFAULT '{}'
                );

                CREATE INDEX IF NOT EXISTS idx_alerts_model_time
                    ON alerts(model_id, timestamp DESC);
                CREATE INDEX IF NOT EXISTS idx_alerts_acknowledged
                    ON alerts(acknowledged, timestamp DESC);
                CREATE INDEX IF NOT EXISTS idx_alerts_severity
                    ON alerts(severity, timestamp DESC);
            """)

    async def _setup_timescaledb(self) -> None:
        """Set up TimescaleDB-specific features."""
        async with self._acquire() as conn:
            # Check if TimescaleDB extension is available
            result = await conn.fetchval(
                "SELECT EXISTS(SELECT 1 FROM pg_extension WHERE extname = 'timescaledb')"
            )

            if not result:
                # Try to create the extension
                try:
                    await conn.execute("CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE")
                except Exception as e:
                    logger.warning(f"TimescaleDB not available: {e}")
                    self.use_timescaledb = False
                    return

            # Convert predictions to hypertable
            try:
                await conn.execute("""
                    SELECT create_hypertable(
                        'predictions',
                        'timestamp',
                        if_not_exists => TRUE,
                        migrate_data => TRUE
                    )
                """)
                logger.info("Predictions table converted to TimescaleDB hypertable")
            except Exception as e:
                logger.warning(f"Could not create hypertable for predictions: {e}")

            # Convert drift_reports to hypertable
            try:
                await conn.execute("""
                    SELECT create_hypertable(
                        'drift_reports',
                        'timestamp',
                        if_not_exists => TRUE,
                        migrate_data => TRUE
                    )
                """)
                logger.info("Drift reports table converted to TimescaleDB hypertable")
            except Exception as e:
                logger.warning(f"Could not create hypertable for drift_reports: {e}")

            # Convert alerts to hypertable
            try:
                await conn.execute("""
                    SELECT create_hypertable(
                        'alerts',
                        'timestamp',
                        if_not_exists => TRUE,
                        migrate_data => TRUE
                    )
                """)
                logger.info("Alerts table converted to TimescaleDB hypertable")
            except Exception as e:
                logger.warning(f"Could not create hypertable for alerts: {e}")

    # --- Model Operations ---

    async def save_model(self, model: ModelConfig) -> ModelConfig:
        """Save a model configuration."""
        async with self._acquire() as conn:
            await conn.execute(
                """
                INSERT INTO models (
                    id, name, version, description, features, prediction_type,
                    created_at, updated_at, drift_check_interval_minutes,
                    min_samples_for_drift, warning_threshold, critical_threshold,
                    alert_on_warning, alert_on_critical, alert_channels, metadata
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16)
                ON CONFLICT (id) DO UPDATE SET
                    name = EXCLUDED.name,
                    version = EXCLUDED.version,
                    description = EXCLUDED.description,
                    features = EXCLUDED.features,
                    updated_at = EXCLUDED.updated_at,
                    drift_check_interval_minutes = EXCLUDED.drift_check_interval_minutes,
                    min_samples_for_drift = EXCLUDED.min_samples_for_drift,
                    warning_threshold = EXCLUDED.warning_threshold,
                    critical_threshold = EXCLUDED.critical_threshold,
                    alert_on_warning = EXCLUDED.alert_on_warning,
                    alert_on_critical = EXCLUDED.alert_on_critical,
                    alert_channels = EXCLUDED.alert_channels,
                    metadata = EXCLUDED.metadata
                """,
                model.id,
                model.name,
                model.version,
                model.description,
                json.dumps([f.model_dump() for f in model.features]),
                model.prediction_type,
                model.created_at,
                model.updated_at,
                model.drift_check_interval_minutes,
                model.min_samples_for_drift,
                model.warning_threshold,
                model.critical_threshold,
                model.alert_on_warning,
                model.alert_on_critical,
                json.dumps(model.alert_channels),
                json.dumps(model.metadata),
            )
        return model

    def _row_to_model(self, row: Any) -> ModelConfig:
        """Convert database row to ModelConfig."""
        features_data = json.loads(row["features"]) if isinstance(row["features"], str) else row["features"]
        alert_channels = json.loads(row["alert_channels"]) if isinstance(row["alert_channels"], str) else row["alert_channels"]
        metadata = json.loads(row["metadata"]) if isinstance(row["metadata"], str) else row["metadata"]

        return ModelConfig(
            id=row["id"],
            name=row["name"],
            version=row["version"],
            description=row["description"],
            features=[Feature(**f) for f in features_data],
            prediction_type=row["prediction_type"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            drift_check_interval_minutes=row["drift_check_interval_minutes"],
            min_samples_for_drift=row["min_samples_for_drift"],
            warning_threshold=row["warning_threshold"],
            critical_threshold=row["critical_threshold"],
            alert_on_warning=row["alert_on_warning"],
            alert_on_critical=row["alert_on_critical"],
            alert_channels=alert_channels,
            metadata=metadata,
        )

    async def get_model(self, model_id: str) -> ModelConfig | None:
        """Get a model by ID."""
        async with self._acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM models WHERE id = $1", model_id
            )
            return self._row_to_model(row) if row else None

    async def get_model_by_name(self, name: str) -> ModelConfig | None:
        """Get a model by name."""
        async with self._acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM models WHERE name = $1", name
            )
            return self._row_to_model(row) if row else None

    async def list_models(
        self, limit: int = 100, offset: int = 0
    ) -> tuple[list[ModelConfig], int]:
        """List all models with pagination."""
        async with self._acquire() as conn:
            total = await conn.fetchval("SELECT COUNT(*) FROM models")

            rows = await conn.fetch(
                "SELECT * FROM models ORDER BY created_at DESC LIMIT $1 OFFSET $2",
                limit, offset
            )
            models = [self._row_to_model(row) for row in rows]

        return models, total

    async def delete_model(self, model_id: str) -> bool:
        """Delete a model and all associated data."""
        async with self._acquire() as conn:
            result = await conn.execute(
                "DELETE FROM models WHERE id = $1", model_id
            )
            return "DELETE 1" in result

    async def update_model(self, model: ModelConfig) -> ModelConfig:
        """Update a model configuration."""
        model.updated_at = datetime.utcnow()
        return await self.save_model(model)

    # --- Prediction Operations ---

    async def save_prediction(self, prediction: Prediction) -> Prediction:
        """Save a single prediction."""
        async with self._acquire() as conn:
            await conn.execute(
                """
                INSERT INTO predictions (
                    id, model_id, timestamp, features, prediction,
                    prediction_proba, actual, metadata
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                """,
                prediction.id,
                prediction.model_id,
                prediction.timestamp,
                json.dumps(prediction.features),
                json.dumps(prediction.prediction),
                json.dumps(prediction.prediction_proba) if prediction.prediction_proba else None,
                json.dumps(prediction.actual) if prediction.actual is not None else None,
                json.dumps(prediction.metadata),
            )
        return prediction

    async def save_predictions_batch(
        self, predictions: list[Prediction]
    ) -> list[Prediction]:
        """Save multiple predictions in a batch."""
        if not predictions:
            return predictions

        async with self._acquire() as conn:
            # Use COPY for better performance with large batches
            await conn.executemany(
                """
                INSERT INTO predictions (
                    id, model_id, timestamp, features, prediction,
                    prediction_proba, actual, metadata
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                """,
                [
                    (
                        p.id,
                        p.model_id,
                        p.timestamp,
                        json.dumps(p.features),
                        json.dumps(p.prediction),
                        json.dumps(p.prediction_proba) if p.prediction_proba else None,
                        json.dumps(p.actual) if p.actual is not None else None,
                        json.dumps(p.metadata),
                    )
                    for p in predictions
                ],
            )
        return predictions

    def _row_to_prediction(self, row: Any) -> Prediction:
        """Convert database row to Prediction."""
        features = json.loads(row["features"]) if isinstance(row["features"], str) else row["features"]
        prediction = json.loads(row["prediction"]) if isinstance(row["prediction"], str) else row["prediction"]
        proba = row["prediction_proba"]
        actual = row["actual"]
        metadata = json.loads(row["metadata"]) if isinstance(row["metadata"], str) else row["metadata"]

        return Prediction(
            id=row["id"],
            model_id=row["model_id"],
            timestamp=row["timestamp"],
            features=features,
            prediction=prediction,
            prediction_proba=json.loads(proba) if isinstance(proba, str) else proba,
            actual=json.loads(actual) if isinstance(actual, str) else actual,
            metadata=metadata,
        )

    async def get_predictions(
        self,
        model_id: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 1000,
        offset: int = 0,
    ) -> tuple[list[Prediction], int]:
        """Get predictions for a model within a time range."""
        async with self._acquire() as conn:
            conditions = ["model_id = $1"]
            params: list[Any] = [model_id]
            param_idx = 2

            if start_time:
                conditions.append(f"timestamp >= ${param_idx}")
                params.append(start_time)
                param_idx += 1
            if end_time:
                conditions.append(f"timestamp < ${param_idx}")
                params.append(end_time)
                param_idx += 1

            where_clause = " AND ".join(conditions)

            total = await conn.fetchval(
                f"SELECT COUNT(*) FROM predictions WHERE {where_clause}",
                *params
            )

            params.extend([limit, offset])
            rows = await conn.fetch(
                f"""
                SELECT * FROM predictions
                WHERE {where_clause}
                ORDER BY timestamp DESC
                LIMIT ${param_idx} OFFSET ${param_idx + 1}
                """,
                *params
            )
            predictions = [self._row_to_prediction(row) for row in rows]

        return predictions, total

    async def get_prediction_count(
        self,
        model_id: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> int:
        """Get count of predictions for a model."""
        async with self._acquire() as conn:
            conditions = ["model_id = $1"]
            params: list[Any] = [model_id]
            param_idx = 2

            if start_time:
                conditions.append(f"timestamp >= ${param_idx}")
                params.append(start_time)
                param_idx += 1
            if end_time:
                conditions.append(f"timestamp < ${param_idx}")
                params.append(end_time)

            where_clause = " AND ".join(conditions)

            return await conn.fetchval(
                f"SELECT COUNT(*) FROM predictions WHERE {where_clause}",
                *params
            )

    async def delete_predictions(
        self,
        model_id: str,
        before: datetime | None = None,
    ) -> int:
        """Delete predictions for a model."""
        async with self._acquire() as conn:
            if before:
                result = await conn.execute(
                    "DELETE FROM predictions WHERE model_id = $1 AND timestamp < $2",
                    model_id, before
                )
            else:
                result = await conn.execute(
                    "DELETE FROM predictions WHERE model_id = $1", model_id
                )

            # Extract count from result string like "DELETE 123"
            parts = result.split()
            return int(parts[1]) if len(parts) > 1 else 0

    # --- Reference Dataset Operations ---

    async def save_reference_dataset(
        self, dataset: ReferenceDataset
    ) -> ReferenceDataset:
        """Save a reference dataset."""
        async with self._acquire() as conn:
            await conn.execute(
                """
                INSERT INTO reference_datasets (
                    id, model_id, created_at, n_samples,
                    feature_statistics, prediction_statistics, metadata
                ) VALUES ($1, $2, $3, $4, $5, $6, $7)
                """,
                dataset.id,
                dataset.model_id,
                dataset.created_at,
                dataset.n_samples,
                json.dumps(dataset.feature_statistics),
                json.dumps(dataset.prediction_statistics) if dataset.prediction_statistics else None,
                json.dumps(dataset.metadata),
            )
        return dataset

    def _row_to_reference_dataset(self, row: Any) -> ReferenceDataset:
        """Convert database row to ReferenceDataset."""
        feature_stats = row["feature_statistics"]
        pred_stats = row["prediction_statistics"]
        metadata = row["metadata"]

        return ReferenceDataset(
            id=row["id"],
            model_id=row["model_id"],
            created_at=row["created_at"],
            n_samples=row["n_samples"],
            feature_statistics=json.loads(feature_stats) if isinstance(feature_stats, str) else feature_stats,
            prediction_statistics=json.loads(pred_stats) if isinstance(pred_stats, str) and pred_stats else pred_stats,
            metadata=json.loads(metadata) if isinstance(metadata, str) else metadata,
        )

    async def get_reference_dataset(self, model_id: str) -> ReferenceDataset | None:
        """Get the latest reference dataset for a model."""
        async with self._acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT * FROM reference_datasets
                WHERE model_id = $1
                ORDER BY created_at DESC
                LIMIT 1
                """,
                model_id
            )
            return self._row_to_reference_dataset(row) if row else None

    async def get_reference_dataset_by_id(
        self, dataset_id: str
    ) -> ReferenceDataset | None:
        """Get a reference dataset by its ID."""
        async with self._acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM reference_datasets WHERE id = $1", dataset_id
            )
            return self._row_to_reference_dataset(row) if row else None

    async def list_reference_datasets(
        self,
        model_id: str,
        limit: int = 10,
    ) -> list[ReferenceDataset]:
        """List reference datasets for a model."""
        async with self._acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT * FROM reference_datasets
                WHERE model_id = $1
                ORDER BY created_at DESC
                LIMIT $2
                """,
                model_id, limit
            )
            return [self._row_to_reference_dataset(row) for row in rows]

    # --- Drift Report Operations ---

    async def save_drift_report(self, report: DriftReport) -> DriftReport:
        """Save a drift report."""
        async with self._acquire() as conn:
            await conn.execute(
                """
                INSERT INTO drift_reports (
                    id, model_id, timestamp, reference_start, reference_end,
                    current_start, current_end, n_reference, n_current,
                    feature_results, prediction_result, overall_status,
                    overall_score, metadata
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)
                """,
                report.id,
                report.model_id,
                report.timestamp,
                report.reference_start,
                report.reference_end,
                report.current_start,
                report.current_end,
                report.n_reference,
                report.n_current,
                json.dumps([r.model_dump() for r in report.feature_results]),
                json.dumps(report.prediction_result.model_dump()) if report.prediction_result else None,
                report.overall_status.value,
                report.overall_score,
                json.dumps(report.metadata),
            )
        return report

    def _row_to_drift_report(self, row: Any) -> DriftReport:
        """Convert database row to DriftReport."""
        feature_results = row["feature_results"]
        pred_result = row["prediction_result"]
        metadata = row["metadata"]

        return DriftReport(
            id=row["id"],
            model_id=row["model_id"],
            timestamp=row["timestamp"],
            reference_start=row["reference_start"],
            reference_end=row["reference_end"],
            current_start=row["current_start"],
            current_end=row["current_end"],
            n_reference=row["n_reference"],
            n_current=row["n_current"],
            feature_results=[
                DriftResult(**r) for r in
                (json.loads(feature_results) if isinstance(feature_results, str) else feature_results)
            ],
            prediction_result=DriftResult(**(json.loads(pred_result) if isinstance(pred_result, str) else pred_result)) if pred_result else None,
            overall_status=DriftStatus(row["overall_status"]),
            overall_score=row["overall_score"],
            metadata=json.loads(metadata) if isinstance(metadata, str) else metadata,
        )

    async def get_drift_report(self, report_id: str) -> DriftReport | None:
        """Get a drift report by ID."""
        async with self._acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM drift_reports WHERE id = $1", report_id
            )
            return self._row_to_drift_report(row) if row else None

    async def get_latest_drift_report(self, model_id: str) -> DriftReport | None:
        """Get the latest drift report for a model."""
        async with self._acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT * FROM drift_reports
                WHERE model_id = $1
                ORDER BY timestamp DESC
                LIMIT 1
                """,
                model_id
            )
            return self._row_to_drift_report(row) if row else None

    async def list_drift_reports(
        self,
        model_id: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[DriftReport], int]:
        """List drift reports for a model."""
        async with self._acquire() as conn:
            conditions = ["model_id = $1"]
            params: list[Any] = [model_id]
            param_idx = 2

            if start_time:
                conditions.append(f"timestamp >= ${param_idx}")
                params.append(start_time)
                param_idx += 1
            if end_time:
                conditions.append(f"timestamp < ${param_idx}")
                params.append(end_time)
                param_idx += 1

            where_clause = " AND ".join(conditions)

            total = await conn.fetchval(
                f"SELECT COUNT(*) FROM drift_reports WHERE {where_clause}",
                *params
            )

            params.extend([limit, offset])
            rows = await conn.fetch(
                f"""
                SELECT * FROM drift_reports
                WHERE {where_clause}
                ORDER BY timestamp DESC
                LIMIT ${param_idx} OFFSET ${param_idx + 1}
                """,
                *params
            )
            reports = [self._row_to_drift_report(row) for row in rows]

        return reports, total

    # --- Alert Operations ---

    async def save_alert(self, alert: Alert) -> Alert:
        """Save an alert."""
        async with self._acquire() as conn:
            await conn.execute(
                """
                INSERT INTO alerts (
                    id, model_id, timestamp, severity, title, message,
                    drift_report_id, acknowledged, acknowledged_at,
                    acknowledged_by, metadata
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                """,
                alert.id,
                alert.model_id,
                alert.timestamp,
                alert.severity.value,
                alert.title,
                alert.message,
                alert.drift_report_id,
                alert.acknowledged,
                alert.acknowledged_at,
                alert.acknowledged_by,
                json.dumps(alert.metadata),
            )
        return alert

    def _row_to_alert(self, row: Any) -> Alert:
        """Convert database row to Alert."""
        metadata = row["metadata"]

        return Alert(
            id=row["id"],
            model_id=row["model_id"],
            timestamp=row["timestamp"],
            severity=AlertSeverity(row["severity"]),
            title=row["title"],
            message=row["message"],
            drift_report_id=row["drift_report_id"],
            acknowledged=row["acknowledged"],
            acknowledged_at=row["acknowledged_at"],
            acknowledged_by=row["acknowledged_by"],
            metadata=json.loads(metadata) if isinstance(metadata, str) else metadata,
        )

    async def get_alert(self, alert_id: str) -> Alert | None:
        """Get an alert by ID."""
        async with self._acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM alerts WHERE id = $1", alert_id
            )
            return self._row_to_alert(row) if row else None

    async def list_alerts(
        self,
        model_id: str | None = None,
        acknowledged: bool | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[Alert], int]:
        """List alerts with filtering."""
        async with self._acquire() as conn:
            conditions = []
            params: list[Any] = []
            param_idx = 1

            if model_id:
                conditions.append(f"model_id = ${param_idx}")
                params.append(model_id)
                param_idx += 1
            if acknowledged is not None:
                conditions.append(f"acknowledged = ${param_idx}")
                params.append(acknowledged)
                param_idx += 1
            if start_time:
                conditions.append(f"timestamp >= ${param_idx}")
                params.append(start_time)
                param_idx += 1
            if end_time:
                conditions.append(f"timestamp < ${param_idx}")
                params.append(end_time)
                param_idx += 1

            where_clause = " AND ".join(conditions) if conditions else "TRUE"

            total = await conn.fetchval(
                f"SELECT COUNT(*) FROM alerts WHERE {where_clause}",
                *params
            )

            params.extend([limit, offset])
            rows = await conn.fetch(
                f"""
                SELECT * FROM alerts
                WHERE {where_clause}
                ORDER BY timestamp DESC
                LIMIT ${param_idx} OFFSET ${param_idx + 1}
                """,
                *params
            )
            alerts = [self._row_to_alert(row) for row in rows]

        return alerts, total

    async def update_alert(self, alert: Alert) -> Alert:
        """Update an alert."""
        async with self._acquire() as conn:
            await conn.execute(
                """
                UPDATE alerts SET
                    acknowledged = $1,
                    acknowledged_at = $2,
                    acknowledged_by = $3,
                    metadata = $4
                WHERE id = $5
                """,
                alert.acknowledged,
                alert.acknowledged_at,
                alert.acknowledged_by,
                json.dumps(alert.metadata),
                alert.id,
            )
        return alert

    async def get_recent_alert_count(
        self,
        model_id: str,
        window_minutes: int,
    ) -> int:
        """Get count of recent alerts for deduplication."""
        cutoff = datetime.utcnow() - timedelta(minutes=window_minutes)
        async with self._acquire() as conn:
            return await conn.fetchval(
                """
                SELECT COUNT(*) FROM alerts
                WHERE model_id = $1 AND timestamp >= $2
                """,
                model_id, cutoff
            )

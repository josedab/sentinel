"""SQLite storage backend for Sentinel."""

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import aiosqlite

from sentinel.core.models import (
    Alert,
    DriftReport,
    DriftResult,
    Feature,
    ModelConfig,
    Prediction,
    ReferenceDataset,
)
from sentinel.core.types import AlertSeverity, DriftStatus
from sentinel.exceptions import StorageError
from sentinel.storage.base import Storage


class SQLiteStorage(Storage):
    """SQLite-based storage backend using aiosqlite."""

    def __init__(
        self,
        db_path: str = "sentinel.db",
        wal_mode: bool = True,
    ) -> None:
        """Initialize SQLite storage.

        Args:
            db_path: Path to SQLite database file.
            wal_mode: Enable WAL mode for better concurrency.
        """
        self.db_path = Path(db_path)
        self.wal_mode = wal_mode
        self._connection: aiosqlite.Connection | None = None

    async def initialize(self) -> None:
        """Initialize database connection and create tables."""
        self._connection = await aiosqlite.connect(str(self.db_path))
        self._connection.row_factory = aiosqlite.Row

        if self.wal_mode:
            await self._connection.execute("PRAGMA journal_mode=WAL")

        await self._connection.execute("PRAGMA foreign_keys=ON")
        await self._create_tables()
        await self._connection.commit()

    async def close(self) -> None:
        """Close database connection."""
        if self._connection:
            await self._connection.close()
            self._connection = None

    @property
    def _conn(self) -> aiosqlite.Connection:
        """Get active connection or raise error."""
        if self._connection is None:
            raise StorageError("Database not initialized. Call initialize() first.")
        return self._connection

    async def _create_tables(self) -> None:
        """Create database tables."""
        await self._conn.executescript("""
            -- Models table
            CREATE TABLE IF NOT EXISTS models (
                id TEXT PRIMARY KEY,
                name TEXT UNIQUE NOT NULL,
                version TEXT NOT NULL,
                description TEXT,
                features TEXT NOT NULL,
                prediction_type TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                drift_check_interval_minutes INTEGER NOT NULL,
                min_samples_for_drift INTEGER NOT NULL,
                warning_threshold REAL NOT NULL,
                critical_threshold REAL NOT NULL,
                alert_on_warning INTEGER NOT NULL,
                alert_on_critical INTEGER NOT NULL,
                alert_channels TEXT NOT NULL,
                metadata TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_models_name ON models(name);

            -- Predictions table
            CREATE TABLE IF NOT EXISTS predictions (
                id TEXT PRIMARY KEY,
                model_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                features TEXT NOT NULL,
                prediction TEXT NOT NULL,
                prediction_proba TEXT,
                actual TEXT,
                metadata TEXT NOT NULL,
                FOREIGN KEY (model_id) REFERENCES models(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_predictions_model_time
                ON predictions(model_id, timestamp);

            -- Reference datasets table
            CREATE TABLE IF NOT EXISTS reference_datasets (
                id TEXT PRIMARY KEY,
                model_id TEXT NOT NULL,
                created_at TEXT NOT NULL,
                n_samples INTEGER NOT NULL,
                feature_statistics TEXT NOT NULL,
                prediction_statistics TEXT,
                metadata TEXT NOT NULL,
                FOREIGN KEY (model_id) REFERENCES models(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_reference_model_time
                ON reference_datasets(model_id, created_at DESC);

            -- Drift reports table
            CREATE TABLE IF NOT EXISTS drift_reports (
                id TEXT PRIMARY KEY,
                model_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                reference_start TEXT NOT NULL,
                reference_end TEXT NOT NULL,
                current_start TEXT NOT NULL,
                current_end TEXT NOT NULL,
                n_reference INTEGER NOT NULL,
                n_current INTEGER NOT NULL,
                feature_results TEXT NOT NULL,
                prediction_result TEXT,
                overall_status TEXT NOT NULL,
                overall_score REAL NOT NULL,
                metadata TEXT NOT NULL,
                FOREIGN KEY (model_id) REFERENCES models(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_drift_reports_model_time
                ON drift_reports(model_id, timestamp DESC);

            -- Alerts table
            CREATE TABLE IF NOT EXISTS alerts (
                id TEXT PRIMARY KEY,
                model_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                severity TEXT NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                drift_report_id TEXT,
                acknowledged INTEGER NOT NULL DEFAULT 0,
                acknowledged_at TEXT,
                acknowledged_by TEXT,
                metadata TEXT NOT NULL,
                FOREIGN KEY (model_id) REFERENCES models(id) ON DELETE CASCADE,
                FOREIGN KEY (drift_report_id) REFERENCES drift_reports(id)
            );
            CREATE INDEX IF NOT EXISTS idx_alerts_model_time
                ON alerts(model_id, timestamp DESC);
            CREATE INDEX IF NOT EXISTS idx_alerts_acknowledged
                ON alerts(acknowledged, timestamp DESC);
        """)

    # --- Model Operations ---

    async def save_model(self, model: ModelConfig) -> ModelConfig:
        """Save a model configuration."""
        await self._conn.execute(
            """
            INSERT INTO models (
                id, name, version, description, features, prediction_type,
                created_at, updated_at, drift_check_interval_minutes,
                min_samples_for_drift, warning_threshold, critical_threshold,
                alert_on_warning, alert_on_critical, alert_channels, metadata
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name=excluded.name, version=excluded.version,
                description=excluded.description, features=excluded.features,
                updated_at=excluded.updated_at,
                drift_check_interval_minutes=excluded.drift_check_interval_minutes,
                min_samples_for_drift=excluded.min_samples_for_drift,
                warning_threshold=excluded.warning_threshold,
                critical_threshold=excluded.critical_threshold,
                alert_on_warning=excluded.alert_on_warning,
                alert_on_critical=excluded.alert_on_critical,
                alert_channels=excluded.alert_channels,
                metadata=excluded.metadata
            """,
            (
                model.id,
                model.name,
                model.version,
                model.description,
                json.dumps([f.model_dump() for f in model.features]),
                model.prediction_type,
                model.created_at.isoformat(),
                model.updated_at.isoformat(),
                model.drift_check_interval_minutes,
                model.min_samples_for_drift,
                model.warning_threshold,
                model.critical_threshold,
                1 if model.alert_on_warning else 0,
                1 if model.alert_on_critical else 0,
                json.dumps(model.alert_channels),
                json.dumps(model.metadata),
            ),
        )
        await self._conn.commit()
        return model

    def _row_to_model(self, row: aiosqlite.Row) -> ModelConfig:
        """Convert database row to ModelConfig."""
        features_data = json.loads(row["features"])
        return ModelConfig(
            id=row["id"],
            name=row["name"],
            version=row["version"],
            description=row["description"],
            features=[Feature(**f) for f in features_data],
            prediction_type=row["prediction_type"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
            drift_check_interval_minutes=row["drift_check_interval_minutes"],
            min_samples_for_drift=row["min_samples_for_drift"],
            warning_threshold=row["warning_threshold"],
            critical_threshold=row["critical_threshold"],
            alert_on_warning=bool(row["alert_on_warning"]),
            alert_on_critical=bool(row["alert_on_critical"]),
            alert_channels=json.loads(row["alert_channels"]),
            metadata=json.loads(row["metadata"]),
        )

    async def get_model(self, model_id: str) -> ModelConfig | None:
        """Get a model by ID."""
        async with self._conn.execute(
            "SELECT * FROM models WHERE id = ?", (model_id,)
        ) as cursor:
            row = await cursor.fetchone()
            return self._row_to_model(row) if row else None

    async def get_model_by_name(self, name: str) -> ModelConfig | None:
        """Get a model by name."""
        async with self._conn.execute(
            "SELECT * FROM models WHERE name = ?", (name,)
        ) as cursor:
            row = await cursor.fetchone()
            return self._row_to_model(row) if row else None

    async def list_models(
        self, limit: int = 100, offset: int = 0
    ) -> tuple[list[ModelConfig], int]:
        """List all models with pagination."""
        async with self._conn.execute("SELECT COUNT(*) FROM models") as cursor:
            total = (await cursor.fetchone())[0]

        async with self._conn.execute(
            "SELECT * FROM models ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (limit, offset),
        ) as cursor:
            rows = await cursor.fetchall()
            models = [self._row_to_model(row) for row in rows]

        return models, total

    async def delete_model(self, model_id: str) -> bool:
        """Delete a model and all associated data."""
        async with self._conn.execute(
            "DELETE FROM models WHERE id = ?", (model_id,)
        ) as cursor:
            await self._conn.commit()
            return cursor.rowcount > 0

    async def update_model(self, model: ModelConfig) -> ModelConfig:
        """Update a model configuration."""
        model.updated_at = datetime.utcnow()
        return await self.save_model(model)

    # --- Prediction Operations ---

    async def save_prediction(self, prediction: Prediction) -> Prediction:
        """Save a single prediction."""
        await self._conn.execute(
            """
            INSERT INTO predictions (
                id, model_id, timestamp, features, prediction,
                prediction_proba, actual, metadata
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                prediction.id,
                prediction.model_id,
                prediction.timestamp.isoformat(),
                json.dumps(prediction.features),
                json.dumps(prediction.prediction),
                json.dumps(prediction.prediction_proba) if prediction.prediction_proba else None,
                json.dumps(prediction.actual) if prediction.actual is not None else None,
                json.dumps(prediction.metadata),
            ),
        )
        await self._conn.commit()
        return prediction

    async def save_predictions_batch(
        self, predictions: list[Prediction]
    ) -> list[Prediction]:
        """Save multiple predictions in a batch."""
        await self._conn.executemany(
            """
            INSERT INTO predictions (
                id, model_id, timestamp, features, prediction,
                prediction_proba, actual, metadata
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    p.id,
                    p.model_id,
                    p.timestamp.isoformat(),
                    json.dumps(p.features),
                    json.dumps(p.prediction),
                    json.dumps(p.prediction_proba) if p.prediction_proba else None,
                    json.dumps(p.actual) if p.actual is not None else None,
                    json.dumps(p.metadata),
                )
                for p in predictions
            ],
        )
        await self._conn.commit()
        return predictions

    def _row_to_prediction(self, row: aiosqlite.Row) -> Prediction:
        """Convert database row to Prediction."""
        proba = row["prediction_proba"]
        actual = row["actual"]
        return Prediction(
            id=row["id"],
            model_id=row["model_id"],
            timestamp=datetime.fromisoformat(row["timestamp"]),
            features=json.loads(row["features"]),
            prediction=json.loads(row["prediction"]),
            prediction_proba=json.loads(proba) if proba else None,
            actual=json.loads(actual) if actual else None,
            metadata=json.loads(row["metadata"]),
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
        conditions = ["model_id = ?"]
        params: list[Any] = [model_id]

        if start_time:
            conditions.append("timestamp >= ?")
            params.append(start_time.isoformat())
        if end_time:
            conditions.append("timestamp < ?")
            params.append(end_time.isoformat())

        where_clause = " AND ".join(conditions)

        # Get total count
        async with self._conn.execute(
            f"SELECT COUNT(*) FROM predictions WHERE {where_clause}", params
        ) as cursor:
            total = (await cursor.fetchone())[0]

        # Get paginated results
        async with self._conn.execute(
            f"""
            SELECT * FROM predictions
            WHERE {where_clause}
            ORDER BY timestamp DESC
            LIMIT ? OFFSET ?
            """,
            params + [limit, offset],
        ) as cursor:
            rows = await cursor.fetchall()
            predictions = [self._row_to_prediction(row) for row in rows]

        return predictions, total

    async def get_prediction_count(
        self,
        model_id: str,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> int:
        """Get count of predictions for a model."""
        conditions = ["model_id = ?"]
        params: list[Any] = [model_id]

        if start_time:
            conditions.append("timestamp >= ?")
            params.append(start_time.isoformat())
        if end_time:
            conditions.append("timestamp < ?")
            params.append(end_time.isoformat())

        where_clause = " AND ".join(conditions)

        async with self._conn.execute(
            f"SELECT COUNT(*) FROM predictions WHERE {where_clause}", params
        ) as cursor:
            return (await cursor.fetchone())[0]

    async def delete_predictions(
        self,
        model_id: str,
        before: datetime | None = None,
    ) -> int:
        """Delete predictions for a model."""
        if before:
            async with self._conn.execute(
                "DELETE FROM predictions WHERE model_id = ? AND timestamp < ?",
                (model_id, before.isoformat()),
            ) as cursor:
                await self._conn.commit()
                return cursor.rowcount
        else:
            async with self._conn.execute(
                "DELETE FROM predictions WHERE model_id = ?", (model_id,)
            ) as cursor:
                await self._conn.commit()
                return cursor.rowcount

    # --- Reference Dataset Operations ---

    async def save_reference_dataset(
        self, dataset: ReferenceDataset
    ) -> ReferenceDataset:
        """Save a reference dataset."""
        await self._conn.execute(
            """
            INSERT INTO reference_datasets (
                id, model_id, created_at, n_samples,
                feature_statistics, prediction_statistics, metadata
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                dataset.id,
                dataset.model_id,
                dataset.created_at.isoformat(),
                dataset.n_samples,
                json.dumps(dataset.feature_statistics),
                json.dumps(dataset.prediction_statistics) if dataset.prediction_statistics else None,
                json.dumps(dataset.metadata),
            ),
        )
        await self._conn.commit()
        return dataset

    def _row_to_reference_dataset(self, row: aiosqlite.Row) -> ReferenceDataset:
        """Convert database row to ReferenceDataset."""
        pred_stats = row["prediction_statistics"]
        return ReferenceDataset(
            id=row["id"],
            model_id=row["model_id"],
            created_at=datetime.fromisoformat(row["created_at"]),
            n_samples=row["n_samples"],
            feature_statistics=json.loads(row["feature_statistics"]),
            prediction_statistics=json.loads(pred_stats) if pred_stats else None,
            metadata=json.loads(row["metadata"]),
        )

    async def get_reference_dataset(self, model_id: str) -> ReferenceDataset | None:
        """Get the latest reference dataset for a model."""
        async with self._conn.execute(
            """
            SELECT * FROM reference_datasets
            WHERE model_id = ?
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (model_id,),
        ) as cursor:
            row = await cursor.fetchone()
            return self._row_to_reference_dataset(row) if row else None

    async def get_reference_dataset_by_id(
        self, dataset_id: str
    ) -> ReferenceDataset | None:
        """Get a reference dataset by its ID."""
        async with self._conn.execute(
            "SELECT * FROM reference_datasets WHERE id = ?", (dataset_id,)
        ) as cursor:
            row = await cursor.fetchone()
            return self._row_to_reference_dataset(row) if row else None

    async def list_reference_datasets(
        self,
        model_id: str,
        limit: int = 10,
    ) -> list[ReferenceDataset]:
        """List reference datasets for a model."""
        async with self._conn.execute(
            """
            SELECT * FROM reference_datasets
            WHERE model_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (model_id, limit),
        ) as cursor:
            rows = await cursor.fetchall()
            return [self._row_to_reference_dataset(row) for row in rows]

    # --- Drift Report Operations ---

    async def save_drift_report(self, report: DriftReport) -> DriftReport:
        """Save a drift report."""
        await self._conn.execute(
            """
            INSERT INTO drift_reports (
                id, model_id, timestamp, reference_start, reference_end,
                current_start, current_end, n_reference, n_current,
                feature_results, prediction_result, overall_status,
                overall_score, metadata
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                report.id,
                report.model_id,
                report.timestamp.isoformat(),
                report.reference_start.isoformat(),
                report.reference_end.isoformat(),
                report.current_start.isoformat(),
                report.current_end.isoformat(),
                report.n_reference,
                report.n_current,
                json.dumps([r.model_dump() for r in report.feature_results]),
                json.dumps(report.prediction_result.model_dump()) if report.prediction_result else None,
                report.overall_status.value,
                report.overall_score,
                json.dumps(report.metadata),
            ),
        )
        await self._conn.commit()
        return report

    def _row_to_drift_report(self, row: aiosqlite.Row) -> DriftReport:
        """Convert database row to DriftReport."""
        feature_results = [
            DriftResult(**r) for r in json.loads(row["feature_results"])
        ]
        pred_result = row["prediction_result"]
        return DriftReport(
            id=row["id"],
            model_id=row["model_id"],
            timestamp=datetime.fromisoformat(row["timestamp"]),
            reference_start=datetime.fromisoformat(row["reference_start"]),
            reference_end=datetime.fromisoformat(row["reference_end"]),
            current_start=datetime.fromisoformat(row["current_start"]),
            current_end=datetime.fromisoformat(row["current_end"]),
            n_reference=row["n_reference"],
            n_current=row["n_current"],
            feature_results=feature_results,
            prediction_result=DriftResult(**json.loads(pred_result)) if pred_result else None,
            overall_status=DriftStatus(row["overall_status"]),
            overall_score=row["overall_score"],
            metadata=json.loads(row["metadata"]),
        )

    async def get_drift_report(self, report_id: str) -> DriftReport | None:
        """Get a drift report by ID."""
        async with self._conn.execute(
            "SELECT * FROM drift_reports WHERE id = ?", (report_id,)
        ) as cursor:
            row = await cursor.fetchone()
            return self._row_to_drift_report(row) if row else None

    async def get_latest_drift_report(self, model_id: str) -> DriftReport | None:
        """Get the latest drift report for a model."""
        async with self._conn.execute(
            """
            SELECT * FROM drift_reports
            WHERE model_id = ?
            ORDER BY timestamp DESC
            LIMIT 1
            """,
            (model_id,),
        ) as cursor:
            row = await cursor.fetchone()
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
        conditions = ["model_id = ?"]
        params: list[Any] = [model_id]

        if start_time:
            conditions.append("timestamp >= ?")
            params.append(start_time.isoformat())
        if end_time:
            conditions.append("timestamp < ?")
            params.append(end_time.isoformat())

        where_clause = " AND ".join(conditions)

        async with self._conn.execute(
            f"SELECT COUNT(*) FROM drift_reports WHERE {where_clause}", params
        ) as cursor:
            total = (await cursor.fetchone())[0]

        async with self._conn.execute(
            f"""
            SELECT * FROM drift_reports
            WHERE {where_clause}
            ORDER BY timestamp DESC
            LIMIT ? OFFSET ?
            """,
            params + [limit, offset],
        ) as cursor:
            rows = await cursor.fetchall()
            reports = [self._row_to_drift_report(row) for row in rows]

        return reports, total

    # --- Alert Operations ---

    async def save_alert(self, alert: Alert) -> Alert:
        """Save an alert."""
        await self._conn.execute(
            """
            INSERT INTO alerts (
                id, model_id, timestamp, severity, title, message,
                drift_report_id, acknowledged, acknowledged_at,
                acknowledged_by, metadata
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                alert.id,
                alert.model_id,
                alert.timestamp.isoformat(),
                alert.severity.value,
                alert.title,
                alert.message,
                alert.drift_report_id,
                1 if alert.acknowledged else 0,
                alert.acknowledged_at.isoformat() if alert.acknowledged_at else None,
                alert.acknowledged_by,
                json.dumps(alert.metadata),
            ),
        )
        await self._conn.commit()
        return alert

    def _row_to_alert(self, row: aiosqlite.Row) -> Alert:
        """Convert database row to Alert."""
        ack_at = row["acknowledged_at"]
        return Alert(
            id=row["id"],
            model_id=row["model_id"],
            timestamp=datetime.fromisoformat(row["timestamp"]),
            severity=AlertSeverity(row["severity"]),
            title=row["title"],
            message=row["message"],
            drift_report_id=row["drift_report_id"],
            acknowledged=bool(row["acknowledged"]),
            acknowledged_at=datetime.fromisoformat(ack_at) if ack_at else None,
            acknowledged_by=row["acknowledged_by"],
            metadata=json.loads(row["metadata"]),
        )

    async def get_alert(self, alert_id: str) -> Alert | None:
        """Get an alert by ID."""
        async with self._conn.execute(
            "SELECT * FROM alerts WHERE id = ?", (alert_id,)
        ) as cursor:
            row = await cursor.fetchone()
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
        conditions = []
        params: list[Any] = []

        if model_id:
            conditions.append("model_id = ?")
            params.append(model_id)
        if acknowledged is not None:
            conditions.append("acknowledged = ?")
            params.append(1 if acknowledged else 0)
        if start_time:
            conditions.append("timestamp >= ?")
            params.append(start_time.isoformat())
        if end_time:
            conditions.append("timestamp < ?")
            params.append(end_time.isoformat())

        where_clause = " AND ".join(conditions) if conditions else "1=1"

        async with self._conn.execute(
            f"SELECT COUNT(*) FROM alerts WHERE {where_clause}", params
        ) as cursor:
            total = (await cursor.fetchone())[0]

        async with self._conn.execute(
            f"""
            SELECT * FROM alerts
            WHERE {where_clause}
            ORDER BY timestamp DESC
            LIMIT ? OFFSET ?
            """,
            params + [limit, offset],
        ) as cursor:
            rows = await cursor.fetchall()
            alerts = [self._row_to_alert(row) for row in rows]

        return alerts, total

    async def update_alert(self, alert: Alert) -> Alert:
        """Update an alert."""
        await self._conn.execute(
            """
            UPDATE alerts SET
                acknowledged = ?,
                acknowledged_at = ?,
                acknowledged_by = ?,
                metadata = ?
            WHERE id = ?
            """,
            (
                1 if alert.acknowledged else 0,
                alert.acknowledged_at.isoformat() if alert.acknowledged_at else None,
                alert.acknowledged_by,
                json.dumps(alert.metadata),
                alert.id,
            ),
        )
        await self._conn.commit()
        return alert

    async def get_recent_alert_count(
        self,
        model_id: str,
        window_minutes: int,
    ) -> int:
        """Get count of recent alerts for deduplication."""
        cutoff = datetime.utcnow() - timedelta(minutes=window_minutes)
        async with self._conn.execute(
            """
            SELECT COUNT(*) FROM alerts
            WHERE model_id = ? AND timestamp >= ?
            """,
            (model_id, cutoff.isoformat()),
        ) as cursor:
            return (await cursor.fetchone())[0]

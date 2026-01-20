"""Overall data monitoring that orchestrates feature and prediction monitors."""

from datetime import datetime, timedelta
from typing import Any

import numpy as np
import numpy.typing as npt
import pandas as pd

from sentinel.core.models import (
    DriftReport,
    DriftResult,
    Feature,
    ModelConfig,
    Prediction,
    ReferenceDataset,
)
from sentinel.core.types import DataType, DriftStatus
from sentinel.monitor.feature_monitor import FeatureMonitor
from sentinel.monitor.prediction_monitor import PredictionMonitor
from sentinel.storage.base import Storage


class DataMonitor:
    """High-level data monitor that orchestrates feature and prediction monitoring.

    This class provides a unified interface for:
    - Setting reference data from predictions or dataframes
    - Running drift checks
    - Generating comprehensive drift reports
    """

    def __init__(
        self,
        model_config: ModelConfig,
        storage: Storage | None = None,
    ) -> None:
        """Initialize data monitor.

        Args:
            model_config: Model configuration.
            storage: Optional storage backend for persistence.
        """
        self.model_config = model_config
        self.storage = storage

        self._feature_monitor = FeatureMonitor(
            model_id=model_config.id,
            features=model_config.features,
            warning_threshold=model_config.warning_threshold,
            critical_threshold=model_config.critical_threshold,
            min_samples=model_config.min_samples_for_drift,
        )

        self._prediction_monitor = PredictionMonitor(
            model_id=model_config.id,
            prediction_type=model_config.prediction_type,
            warning_threshold=model_config.warning_threshold,
            critical_threshold=model_config.critical_threshold,
            min_samples=model_config.min_samples_for_drift,
        )

        self._reference_start: datetime | None = None
        self._reference_end: datetime | None = None

    def set_reference_from_predictions(
        self,
        predictions: list[Prediction],
    ) -> ReferenceDataset:
        """Set reference data from a list of predictions.

        Args:
            predictions: List of Prediction objects.

        Returns:
            ReferenceDataset containing computed statistics.
        """
        if not predictions:
            raise ValueError("No predictions provided")

        # Extract feature data
        feature_data: dict[str, list[Any]] = {}
        prediction_values: list[Any] = []
        prediction_probas: list[list[float]] = []

        for pred in predictions:
            for name, value in pred.features.items():
                if name not in feature_data:
                    feature_data[name] = []
                feature_data[name].append(value)

            prediction_values.append(pred.prediction)
            if pred.prediction_proba:
                prediction_probas.append(pred.prediction_proba)

        # Set reference for features
        feature_arrays = {
            name: np.array(values) for name, values in feature_data.items()
        }
        self._feature_monitor.set_reference_from_dict(feature_arrays)

        # Set reference for predictions
        self._prediction_monitor.set_reference_predictions(np.array(prediction_values))

        if prediction_probas:
            self._prediction_monitor.set_reference_probabilities(
                np.array(prediction_probas)
            )

        # Record time range
        timestamps = [p.timestamp for p in predictions]
        self._reference_start = min(timestamps)
        self._reference_end = max(timestamps)

        return self._export_reference_dataset()

    def set_reference_from_dataframe(
        self,
        df: pd.DataFrame,
        prediction_column: str = "prediction",
        proba_columns: list[str] | None = None,
        exclude_columns: list[str] | None = None,
    ) -> ReferenceDataset:
        """Set reference data from a pandas DataFrame.

        Args:
            df: DataFrame with features and predictions.
            prediction_column: Name of prediction column.
            proba_columns: Names of probability columns.
            exclude_columns: Columns to exclude from feature monitoring.

        Returns:
            ReferenceDataset containing computed statistics.
        """
        exclude = set(exclude_columns or [])
        exclude.add(prediction_column)
        if proba_columns:
            exclude.update(proba_columns)

        # Extract feature columns
        feature_columns = [c for c in df.columns if c not in exclude]
        feature_data = {col: df[col].values for col in feature_columns}
        self._feature_monitor.set_reference_from_dict(feature_data)

        # Set prediction reference
        if prediction_column in df.columns:
            self._prediction_monitor.set_reference_predictions(
                df[prediction_column].values
            )

        if proba_columns and all(c in df.columns for c in proba_columns):
            probas = df[proba_columns].values
            self._prediction_monitor.set_reference_probabilities(probas)

        self._reference_start = datetime.utcnow()
        self._reference_end = datetime.utcnow()

        return self._export_reference_dataset()

    def _export_reference_dataset(self) -> ReferenceDataset:
        """Export current reference as ReferenceDataset."""
        feature_stats = self._feature_monitor.get_reference_stats()
        pred_stats = self._prediction_monitor.get_reference_stats()

        n_samples = 0
        for stats in feature_stats.values():
            if "n" in stats:
                n_samples = max(n_samples, int(stats["n"]))

        return ReferenceDataset(
            model_id=self.model_config.id,
            n_samples=n_samples,
            feature_statistics=feature_stats,
            prediction_statistics=pred_stats,
        )

    async def check_drift(
        self,
        current_predictions: list[Prediction] | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> DriftReport:
        """Check drift for current data.

        Args:
            current_predictions: Predictions to check (optional if storage set).
            start_time: Start of current period.
            end_time: End of current period.

        Returns:
            Comprehensive DriftReport.
        """
        end_time = end_time or datetime.utcnow()
        start_time = start_time or (
            end_time - timedelta(hours=self.model_config.drift_check_interval_minutes / 60)
        )

        # Get predictions from storage if not provided
        if current_predictions is None and self.storage:
            preds, _ = await self.storage.get_predictions(
                model_id=self.model_config.id,
                start_time=start_time,
                end_time=end_time,
            )
            current_predictions = preds

        if not current_predictions:
            return self._create_empty_report(start_time, end_time)

        # Extract current data
        feature_data, pred_values, pred_probas = self._extract_data(
            current_predictions
        )

        # Run drift checks
        feature_results = self._feature_monitor.check_all_drift(feature_data)

        prediction_result = None
        if pred_values:
            try:
                prediction_result = self._prediction_monitor.check_prediction_drift(
                    np.array(pred_values)
                )
            except Exception:
                pass

        # Compute overall status
        all_results = feature_results.copy()
        if prediction_result:
            all_results.append(prediction_result)

        overall_status = self._feature_monitor.get_overall_status(all_results)
        overall_score = self._feature_monitor.get_overall_score(all_results)

        # Create report
        report = DriftReport(
            model_id=self.model_config.id,
            reference_start=self._reference_start or datetime.utcnow(),
            reference_end=self._reference_end or datetime.utcnow(),
            current_start=start_time,
            current_end=end_time,
            n_reference=self.model_config.min_samples_for_drift,
            n_current=len(current_predictions),
            feature_results=feature_results,
            prediction_result=prediction_result,
            overall_status=overall_status,
            overall_score=overall_score,
        )

        # Save to storage if available
        if self.storage:
            await self.storage.save_drift_report(report)

        return report

    def check_drift_sync(
        self,
        current_data: dict[str, npt.NDArray[Any]],
        current_predictions: npt.NDArray[Any] | None = None,
    ) -> DriftReport:
        """Synchronous drift check for direct data input.

        Args:
            current_data: Dict of feature name to current values.
            current_predictions: Current prediction values.

        Returns:
            DriftReport with results.
        """
        now = datetime.utcnow()

        # Run feature drift checks
        feature_results = self._feature_monitor.check_all_drift(current_data)

        # Run prediction drift check
        prediction_result = None
        if current_predictions is not None:
            try:
                prediction_result = self._prediction_monitor.check_prediction_drift(
                    current_predictions
                )
            except Exception:
                pass

        all_results = feature_results.copy()
        if prediction_result:
            all_results.append(prediction_result)

        overall_status = self._feature_monitor.get_overall_status(all_results)
        overall_score = self._feature_monitor.get_overall_score(all_results)

        n_current = 0
        for arr in current_data.values():
            n_current = max(n_current, len(arr))

        return DriftReport(
            model_id=self.model_config.id,
            reference_start=self._reference_start or now,
            reference_end=self._reference_end or now,
            current_start=now,
            current_end=now,
            n_reference=self.model_config.min_samples_for_drift,
            n_current=n_current,
            feature_results=feature_results,
            prediction_result=prediction_result,
            overall_status=overall_status,
            overall_score=overall_score,
        )

    def _extract_data(
        self,
        predictions: list[Prediction],
    ) -> tuple[dict[str, npt.NDArray[Any]], list[Any], list[list[float]]]:
        """Extract feature and prediction data from predictions."""
        feature_data: dict[str, list[Any]] = {}
        pred_values: list[Any] = []
        pred_probas: list[list[float]] = []

        for pred in predictions:
            for name, value in pred.features.items():
                if name not in feature_data:
                    feature_data[name] = []
                feature_data[name].append(value)

            pred_values.append(pred.prediction)
            if pred.prediction_proba:
                pred_probas.append(pred.prediction_proba)

        feature_arrays = {
            name: np.array(values) for name, values in feature_data.items()
        }

        return feature_arrays, pred_values, pred_probas

    def _create_empty_report(
        self,
        start_time: datetime,
        end_time: datetime,
    ) -> DriftReport:
        """Create an empty report when no data available."""
        return DriftReport(
            model_id=self.model_config.id,
            reference_start=self._reference_start or datetime.utcnow(),
            reference_end=self._reference_end or datetime.utcnow(),
            current_start=start_time,
            current_end=end_time,
            n_reference=0,
            n_current=0,
            feature_results=[],
            prediction_result=None,
            overall_status=DriftStatus.UNKNOWN,
            overall_score=0.0,
            metadata={"empty": True, "reason": "No current data available"},
        )

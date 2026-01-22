"""Performance metrics calculation for model evaluation.

This module provides comprehensive metrics for evaluating
model performance using matched predictions and ground truth.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)


class MetricType(str, Enum):
    """Types of performance metrics."""

    # Classification metrics
    ACCURACY = "accuracy"
    PRECISION = "precision"
    RECALL = "recall"
    F1_SCORE = "f1_score"
    AUC_ROC = "auc_roc"
    LOG_LOSS = "log_loss"

    # Regression metrics
    MAE = "mae"
    MSE = "mse"
    RMSE = "rmse"
    MAPE = "mape"
    R2 = "r2"

    # Ranking metrics
    NDCG = "ndcg"
    MRR = "mrr"
    MAP = "map"

    # Business metrics
    CONVERSION_RATE = "conversion_rate"
    REVENUE_IMPACT = "revenue_impact"
    COST_SAVINGS = "cost_savings"


@dataclass
class PerformanceMetrics:
    """Collection of performance metrics.

    Attributes:
        model_id: Model identifier.
        metrics: Dictionary of metric values.
        sample_size: Number of samples used.
        period_start: Start of measurement period.
        period_end: End of measurement period.
    """

    model_id: str
    metrics: dict[str, float] = field(default_factory=dict)
    sample_size: int = 0
    period_start: datetime = field(default_factory=datetime.utcnow)
    period_end: datetime = field(default_factory=datetime.utcnow)
    metadata: dict[str, Any] = field(default_factory=dict)

    def get(self, metric: MetricType | str) -> float | None:
        """Get a specific metric value.

        Args:
            metric: Metric type or name.

        Returns:
            Metric value or None if not available.
        """
        key = metric.value if isinstance(metric, MetricType) else metric
        return self.metrics.get(key)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "model_id": self.model_id,
            "metrics": self.metrics,
            "sample_size": self.sample_size,
            "period_start": self.period_start.isoformat(),
            "period_end": self.period_end.isoformat(),
            "metadata": self.metadata,
        }


@dataclass
class PerformanceReport:
    """Performance report with metrics and analysis.

    Attributes:
        report_id: Unique identifier.
        model_id: Model identifier.
        current_metrics: Current period metrics.
        baseline_metrics: Baseline/historical metrics for comparison.
        degradation: Detected degradation indicators.
        timestamp: Report generation time.
    """

    report_id: str
    model_id: str
    current_metrics: PerformanceMetrics
    baseline_metrics: PerformanceMetrics | None = None
    degradation: dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    recommendations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "report_id": self.report_id,
            "model_id": self.model_id,
            "current_metrics": self.current_metrics.to_dict(),
            "baseline_metrics": (
                self.baseline_metrics.to_dict() if self.baseline_metrics else None
            ),
            "degradation": self.degradation,
            "timestamp": self.timestamp.isoformat(),
            "recommendations": self.recommendations,
        }


class PerformanceCalculator:
    """Calculator for model performance metrics.

    Supports classification, regression, and ranking metrics
    with windowed and cumulative calculations.

    Example:
        ```python
        calculator = PerformanceCalculator(storage)

        # Calculate metrics for a time window
        metrics = await calculator.calculate(
            model_id="my-model",
            window_hours=24,
            metrics=[MetricType.ACCURACY, MetricType.F1_SCORE],
        )

        # Generate full report
        report = await calculator.generate_report("my-model")
        ```
    """

    def __init__(
        self,
        storage: Any,
        default_window_hours: int = 24,
    ) -> None:
        """Initialize calculator.

        Args:
            storage: Storage backend.
            default_window_hours: Default time window for calculations.
        """
        self.storage = storage
        self.default_window_hours = default_window_hours

    async def calculate(
        self,
        model_id: str,
        metrics: list[MetricType] | None = None,
        window_hours: int | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> PerformanceMetrics:
        """Calculate performance metrics.

        Args:
            model_id: Model identifier.
            metrics: Metrics to calculate (None for all applicable).
            window_hours: Time window in hours.
            start_time: Explicit start time.
            end_time: Explicit end time.

        Returns:
            Calculated metrics.
        """
        # Determine time range
        end = end_time or datetime.utcnow()
        if start_time:
            start = start_time
        else:
            hours = window_hours or self.default_window_hours
            start = end - timedelta(hours=hours)

        # Get matched predictions
        matches = await self.storage.get_matches(
            model_id=model_id,
            start_time=start,
            end_time=end,
        )

        if not matches:
            return PerformanceMetrics(
                model_id=model_id,
                sample_size=0,
                period_start=start,
                period_end=end,
            )

        # Extract values
        predicted = [m.predicted_value for m in matches]
        actual = [m.actual_value for m in matches]

        # Detect task type
        task_type = self._detect_task_type(actual)

        # Calculate metrics
        calculated = {}

        if task_type == "classification":
            calculated.update(self._calculate_classification_metrics(predicted, actual))
        elif task_type == "regression":
            calculated.update(self._calculate_regression_metrics(predicted, actual))

        # Filter to requested metrics
        if metrics:
            metric_keys = [m.value for m in metrics]
            calculated = {k: v for k, v in calculated.items() if k in metric_keys}

        return PerformanceMetrics(
            model_id=model_id,
            metrics=calculated,
            sample_size=len(matches),
            period_start=start,
            period_end=end,
            metadata={"task_type": task_type},
        )

    async def generate_report(
        self,
        model_id: str,
        current_window_hours: int = 24,
        baseline_window_hours: int = 168,  # 1 week
    ) -> PerformanceReport:
        """Generate comprehensive performance report.

        Args:
            model_id: Model identifier.
            current_window_hours: Window for current metrics.
            baseline_window_hours: Window for baseline metrics.

        Returns:
            Performance report.
        """
        from uuid import uuid4

        # Calculate current metrics
        current = await self.calculate(
            model_id=model_id,
            window_hours=current_window_hours,
        )

        # Calculate baseline metrics
        now = datetime.utcnow()
        baseline_end = now - timedelta(hours=current_window_hours)
        baseline_start = baseline_end - timedelta(hours=baseline_window_hours)

        baseline = await self.calculate(
            model_id=model_id,
            start_time=baseline_start,
            end_time=baseline_end,
        )

        # Detect degradation
        degradation = self._detect_degradation(current, baseline)

        # Generate recommendations
        recommendations = self._generate_recommendations(current, baseline, degradation)

        return PerformanceReport(
            report_id=str(uuid4()),
            model_id=model_id,
            current_metrics=current,
            baseline_metrics=baseline,
            degradation=degradation,
            recommendations=recommendations,
        )

    async def get_metric_history(
        self,
        model_id: str,
        metric: MetricType,
        window_hours: int = 168,
        granularity_hours: int = 1,
    ) -> list[dict[str, Any]]:
        """Get historical metric values.

        Args:
            model_id: Model identifier.
            metric: Metric to retrieve.
            window_hours: Total time window.
            granularity_hours: Granularity of data points.

        Returns:
            List of metric values with timestamps.
        """
        end = datetime.utcnow()
        start = end - timedelta(hours=window_hours)

        history = []
        current = start

        while current < end:
            period_end = min(current + timedelta(hours=granularity_hours), end)

            metrics = await self.calculate(
                model_id=model_id,
                metrics=[metric],
                start_time=current,
                end_time=period_end,
            )

            value = metrics.get(metric)
            if value is not None:
                history.append({
                    "timestamp": current.isoformat(),
                    "value": value,
                    "sample_size": metrics.sample_size,
                })

            current = period_end

        return history

    def _detect_task_type(self, actual: list[Any]) -> str:
        """Detect the ML task type from actual values.

        Args:
            actual: List of actual values.

        Returns:
            Task type: 'classification' or 'regression'.
        """
        # Check if values are discrete (classification) or continuous (regression)
        unique_values = set(actual)

        # If few unique values or non-numeric, likely classification
        if len(unique_values) <= 10:
            return "classification"

        # Check if values are numeric
        sample = actual[:100]
        numeric_count = sum(1 for v in sample if isinstance(v, (int, float)))

        if numeric_count / len(sample) > 0.9:
            return "regression"

        return "classification"

    def _calculate_classification_metrics(
        self,
        predicted: list[Any],
        actual: list[Any],
    ) -> dict[str, float]:
        """Calculate classification metrics.

        Args:
            predicted: Predicted values.
            actual: Actual values.

        Returns:
            Dictionary of metrics.
        """
        metrics = {}

        # Accuracy
        correct = sum(1 for p, a in zip(predicted, actual) if p == a)
        metrics["accuracy"] = correct / len(actual) if actual else 0

        # For binary classification
        classes = list(set(actual))
        if len(classes) == 2:
            pos_class = classes[1] if 1 in classes else classes[0]

            tp = sum(1 for p, a in zip(predicted, actual) if p == pos_class and a == pos_class)
            fp = sum(1 for p, a in zip(predicted, actual) if p == pos_class and a != pos_class)
            fn = sum(1 for p, a in zip(predicted, actual) if p != pos_class and a == pos_class)

            # Precision
            metrics["precision"] = tp / (tp + fp) if (tp + fp) > 0 else 0

            # Recall
            metrics["recall"] = tp / (tp + fn) if (tp + fn) > 0 else 0

            # F1
            p, r = metrics["precision"], metrics["recall"]
            metrics["f1_score"] = 2 * p * r / (p + r) if (p + r) > 0 else 0

        return metrics

    def _calculate_regression_metrics(
        self,
        predicted: list[Any],
        actual: list[Any],
    ) -> dict[str, float]:
        """Calculate regression metrics.

        Args:
            predicted: Predicted values.
            actual: Actual values.

        Returns:
            Dictionary of metrics.
        """
        metrics = {}

        try:
            pred_arr = np.array([float(p) for p in predicted])
            actual_arr = np.array([float(a) for a in actual])

            # MAE
            metrics["mae"] = float(np.mean(np.abs(pred_arr - actual_arr)))

            # MSE
            mse = float(np.mean((pred_arr - actual_arr) ** 2))
            metrics["mse"] = mse

            # RMSE
            metrics["rmse"] = float(np.sqrt(mse))

            # MAPE (avoid division by zero)
            non_zero_mask = actual_arr != 0
            if non_zero_mask.any():
                mape = np.mean(
                    np.abs((actual_arr[non_zero_mask] - pred_arr[non_zero_mask]) / actual_arr[non_zero_mask])
                ) * 100
                metrics["mape"] = float(mape)

            # R2
            ss_res = np.sum((actual_arr - pred_arr) ** 2)
            ss_tot = np.sum((actual_arr - np.mean(actual_arr)) ** 2)
            metrics["r2"] = float(1 - ss_res / ss_tot) if ss_tot != 0 else 0

        except (ValueError, TypeError) as e:
            logger.warning(f"Error calculating regression metrics: {e}")

        return metrics

    def _detect_degradation(
        self,
        current: PerformanceMetrics,
        baseline: PerformanceMetrics,
    ) -> dict[str, Any]:
        """Detect performance degradation.

        Args:
            current: Current metrics.
            baseline: Baseline metrics.

        Returns:
            Degradation indicators.
        """
        degradation = {
            "detected": False,
            "metrics": {},
            "severity": "none",
        }

        if not baseline.metrics or baseline.sample_size < 10:
            return degradation

        # Compare each metric
        for metric_name, current_value in current.metrics.items():
            baseline_value = baseline.metrics.get(metric_name)
            if baseline_value is None:
                continue

            # Calculate change
            if baseline_value != 0:
                change_pct = ((current_value - baseline_value) / abs(baseline_value)) * 100
            else:
                change_pct = 100 if current_value != 0 else 0

            # Determine if degradation (depends on metric direction)
            higher_is_better = metric_name in [
                "accuracy", "precision", "recall", "f1_score", "auc_roc", "r2",
                "ndcg", "mrr", "map", "conversion_rate"
            ]

            is_degraded = (
                (higher_is_better and change_pct < -5) or
                (not higher_is_better and change_pct > 10)
            )

            if is_degraded:
                degradation["detected"] = True
                degradation["metrics"][metric_name] = {
                    "current": current_value,
                    "baseline": baseline_value,
                    "change_percent": change_pct,
                }

        # Determine severity
        if degradation["detected"]:
            max_degradation = max(
                abs(m["change_percent"])
                for m in degradation["metrics"].values()
            )
            if max_degradation > 20:
                degradation["severity"] = "critical"
            elif max_degradation > 10:
                degradation["severity"] = "warning"
            else:
                degradation["severity"] = "minor"

        return degradation

    def _generate_recommendations(
        self,
        current: PerformanceMetrics,
        baseline: PerformanceMetrics,
        degradation: dict[str, Any],
    ) -> list[str]:
        """Generate actionable recommendations.

        Args:
            current: Current metrics.
            baseline: Baseline metrics.
            degradation: Degradation analysis.

        Returns:
            List of recommendations.
        """
        recommendations = []

        if current.sample_size < 100:
            recommendations.append(
                "Low sample size detected. Collect more ground truth data for reliable metrics."
            )

        if degradation["detected"]:
            severity = degradation["severity"]

            if severity == "critical":
                recommendations.append(
                    "Critical performance degradation detected. "
                    "Consider rolling back to previous model version."
                )
                recommendations.append(
                    "Investigate recent data drift reports for correlation with degradation."
                )

            elif severity == "warning":
                recommendations.append(
                    "Performance degradation detected. Monitor closely and prepare rollback plan."
                )

            # Metric-specific recommendations
            for metric_name, info in degradation.get("metrics", {}).items():
                if metric_name == "precision" and info["change_percent"] < -10:
                    recommendations.append(
                        "Precision dropped significantly. Consider adjusting classification threshold."
                    )
                elif metric_name == "recall" and info["change_percent"] < -10:
                    recommendations.append(
                        "Recall dropped significantly. Review false negative cases."
                    )
                elif metric_name == "accuracy" and info["change_percent"] < -5:
                    recommendations.append(
                        "Accuracy degradation may indicate feature drift or concept drift."
                    )

        return recommendations

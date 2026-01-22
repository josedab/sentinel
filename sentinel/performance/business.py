"""Business impact quantification for model performance.

This module provides tools for measuring the business impact
of model performance and degradation.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable

import numpy as np

logger = logging.getLogger(__name__)


class BusinessMetricType(str, Enum):
    """Types of business metrics."""

    REVENUE = "revenue"
    COST = "cost"
    CONVERSION = "conversion"
    ENGAGEMENT = "engagement"
    RETENTION = "retention"
    FRAUD_LOSS = "fraud_loss"
    CHURN = "churn"
    CUSTOM = "custom"


@dataclass
class BusinessMetric:
    """Business metric definition.

    Attributes:
        name: Metric name.
        metric_type: Type of metric.
        value_per_tp: Value for true positive.
        cost_per_fp: Cost for false positive.
        cost_per_fn: Cost for false negative.
        currency: Currency code.
    """

    name: str
    metric_type: BusinessMetricType
    value_per_tp: float = 0.0
    cost_per_fp: float = 0.0
    cost_per_fn: float = 0.0
    value_per_tn: float = 0.0
    currency: str = "USD"
    description: str = ""

    def calculate_value(
        self,
        tp: int,
        fp: int,
        fn: int,
        tn: int,
    ) -> float:
        """Calculate total business value.

        Args:
            tp: True positives.
            fp: False positives.
            fn: False negatives.
            tn: True negatives.

        Returns:
            Total business value.
        """
        return (
            tp * self.value_per_tp
            - fp * self.cost_per_fp
            - fn * self.cost_per_fn
            + tn * self.value_per_tn
        )


@dataclass
class ImpactReport:
    """Business impact report.

    Attributes:
        model_id: Model identifier.
        period_start: Start of period.
        period_end: End of period.
        total_value: Total business value.
        opportunity_cost: Lost value due to errors.
        metrics: Individual metric values.
    """

    model_id: str
    period_start: datetime
    period_end: datetime
    total_value: float
    opportunity_cost: float
    potential_value: float
    efficiency_ratio: float
    currency: str = "USD"
    metrics: dict[str, float] = field(default_factory=dict)
    breakdown: dict[str, Any] = field(default_factory=dict)
    recommendations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "model_id": self.model_id,
            "period": {
                "start": self.period_start.isoformat(),
                "end": self.period_end.isoformat(),
            },
            "total_value": self.total_value,
            "opportunity_cost": self.opportunity_cost,
            "potential_value": self.potential_value,
            "efficiency_ratio": self.efficiency_ratio,
            "currency": self.currency,
            "metrics": self.metrics,
            "breakdown": self.breakdown,
            "recommendations": self.recommendations,
        }


class BusinessImpactCalculator:
    """Calculator for business impact of model performance.

    Quantifies the monetary value of model predictions and
    the cost of errors.

    Example:
        ```python
        calculator = BusinessImpactCalculator(storage)

        # Define business metrics
        calculator.register_metric(BusinessMetric(
            name="fraud_detection",
            metric_type=BusinessMetricType.FRAUD_LOSS,
            value_per_tp=500.0,  # Fraud prevented
            cost_per_fp=10.0,    # Customer friction
            cost_per_fn=1000.0,  # Fraud not caught
        ))

        # Calculate impact
        report = await calculator.calculate_impact(
            model_id="fraud-model",
            window_days=30,
        )
        ```
    """

    def __init__(
        self,
        storage: Any,
        default_currency: str = "USD",
    ) -> None:
        """Initialize calculator.

        Args:
            storage: Storage backend.
            default_currency: Default currency.
        """
        self.storage = storage
        self.default_currency = default_currency
        self._metrics: dict[str, BusinessMetric] = {}
        self._custom_calculators: dict[str, Callable[..., float]] = {}

    def register_metric(self, metric: BusinessMetric) -> None:
        """Register a business metric.

        Args:
            metric: Business metric to register.
        """
        self._metrics[metric.name] = metric
        logger.info(f"Registered business metric: {metric.name}")

    def register_custom_calculator(
        self,
        name: str,
        calculator: Callable[[list[Any]], float],
    ) -> None:
        """Register a custom impact calculator.

        Args:
            name: Calculator name.
            calculator: Function that takes matches and returns value.
        """
        self._custom_calculators[name] = calculator

    async def calculate_impact(
        self,
        model_id: str,
        window_days: int = 30,
        metric_name: str | None = None,
    ) -> ImpactReport:
        """Calculate business impact.

        Args:
            model_id: Model identifier.
            window_days: Analysis window.
            metric_name: Specific metric (None for all).

        Returns:
            Impact report.
        """
        end = datetime.utcnow()
        start = end - timedelta(days=window_days)

        # Get matched predictions
        matches = await self.storage.get_matches(
            model_id=model_id,
            start_time=start,
            end_time=end,
        )

        if not matches:
            return ImpactReport(
                model_id=model_id,
                period_start=start,
                period_end=end,
                total_value=0.0,
                opportunity_cost=0.0,
                potential_value=0.0,
                efficiency_ratio=0.0,
            )

        # Calculate confusion matrix
        confusion = self._calculate_confusion_matrix(matches)

        # Calculate impact for each metric
        metrics_to_calculate = (
            [self._metrics[metric_name]] if metric_name and metric_name in self._metrics
            else list(self._metrics.values())
        )

        total_value = 0.0
        opportunity_cost = 0.0
        potential_value = 0.0
        metric_values = {}
        breakdown = {
            "confusion_matrix": confusion,
            "predictions_count": len(matches),
        }

        for metric in metrics_to_calculate:
            value = metric.calculate_value(
                tp=confusion["tp"],
                fp=confusion["fp"],
                fn=confusion["fn"],
                tn=confusion["tn"],
            )
            metric_values[metric.name] = value
            total_value += value

            # Calculate potential (perfect predictions)
            perfect_value = (
                (confusion["tp"] + confusion["fn"]) * metric.value_per_tp +
                (confusion["tn"] + confusion["fp"]) * metric.value_per_tn
            )
            potential_value += perfect_value

            # Calculate opportunity cost
            opp_cost = (
                confusion["fp"] * metric.cost_per_fp +
                confusion["fn"] * metric.cost_per_fn
            )
            opportunity_cost += opp_cost

        # Apply custom calculators
        for calc_name, calculator in self._custom_calculators.items():
            try:
                custom_value = calculator(matches)
                metric_values[calc_name] = custom_value
                total_value += custom_value
            except Exception as e:
                logger.warning(f"Custom calculator {calc_name} failed: {e}")

        # Calculate efficiency
        efficiency = total_value / potential_value if potential_value > 0 else 0

        # Generate recommendations
        recommendations = self._generate_recommendations(
            confusion, opportunity_cost, efficiency
        )

        return ImpactReport(
            model_id=model_id,
            period_start=start,
            period_end=end,
            total_value=total_value,
            opportunity_cost=opportunity_cost,
            potential_value=potential_value,
            efficiency_ratio=efficiency,
            currency=self.default_currency,
            metrics=metric_values,
            breakdown=breakdown,
            recommendations=recommendations,
        )

    async def calculate_degradation_cost(
        self,
        model_id: str,
        baseline_window_days: int = 30,
        current_window_days: int = 7,
    ) -> dict[str, Any]:
        """Calculate cost of performance degradation.

        Args:
            model_id: Model identifier.
            baseline_window_days: Baseline period.
            current_window_days: Current period.

        Returns:
            Degradation cost analysis.
        """
        now = datetime.utcnow()

        # Get baseline performance
        baseline_end = now - timedelta(days=current_window_days)
        baseline_start = baseline_end - timedelta(days=baseline_window_days)

        baseline_matches = await self.storage.get_matches(
            model_id=model_id,
            start_time=baseline_start,
            end_time=baseline_end,
        )

        # Get current performance
        current_start = now - timedelta(days=current_window_days)

        current_matches = await self.storage.get_matches(
            model_id=model_id,
            start_time=current_start,
            end_time=now,
        )

        # Calculate metrics
        baseline_confusion = self._calculate_confusion_matrix(baseline_matches)
        current_confusion = self._calculate_confusion_matrix(current_matches)

        # Normalize to same volume
        scale_factor = len(current_matches) / len(baseline_matches) if baseline_matches else 1

        degradation_cost = 0.0
        metric_degradation = {}

        for metric in self._metrics.values():
            baseline_value = metric.calculate_value(**baseline_confusion) * scale_factor
            current_value = metric.calculate_value(**current_confusion)

            delta = current_value - baseline_value
            if delta < 0:  # Degradation
                degradation_cost += abs(delta)
                metric_degradation[metric.name] = {
                    "baseline_value": baseline_value,
                    "current_value": current_value,
                    "degradation": abs(delta),
                }

        return {
            "model_id": model_id,
            "total_degradation_cost": degradation_cost,
            "metric_degradation": metric_degradation,
            "baseline_period": {
                "start": baseline_start.isoformat(),
                "end": baseline_end.isoformat(),
                "samples": len(baseline_matches),
            },
            "current_period": {
                "start": current_start.isoformat(),
                "end": now.isoformat(),
                "samples": len(current_matches),
            },
            "currency": self.default_currency,
        }

    async def project_impact(
        self,
        model_id: str,
        projected_days: int = 30,
        performance_change: float = 0.0,
    ) -> dict[str, Any]:
        """Project future business impact.

        Args:
            model_id: Model identifier.
            projected_days: Days to project.
            performance_change: Expected performance change (e.g., -0.05 for 5% drop).

        Returns:
            Projected impact.
        """
        # Get current daily run rate
        current_report = await self.calculate_impact(model_id, window_days=7)
        daily_value = current_report.total_value / 7

        # Project future value
        projected_base = daily_value * projected_days

        # Apply performance change
        # Simplified: assume linear relationship
        impact_multiplier = 1 + (performance_change * 2)  # 5% perf drop = 10% value impact
        projected_with_change = projected_base * impact_multiplier

        return {
            "model_id": model_id,
            "projection_days": projected_days,
            "current_daily_value": daily_value,
            "projected_base_value": projected_base,
            "performance_change": performance_change,
            "projected_value_with_change": projected_with_change,
            "projected_impact": projected_with_change - projected_base,
            "currency": self.default_currency,
        }

    async def get_value_at_risk(
        self,
        model_id: str,
        drift_score: float,
        confidence_level: float = 0.95,
    ) -> dict[str, Any]:
        """Calculate value at risk based on drift.

        Args:
            model_id: Model identifier.
            drift_score: Current drift score.
            confidence_level: VaR confidence level.

        Returns:
            Value at risk analysis.
        """
        # Get historical data for volatility
        reports = []
        for days_back in range(30):
            start = datetime.utcnow() - timedelta(days=days_back + 1)
            end = datetime.utcnow() - timedelta(days=days_back)

            matches = await self.storage.get_matches(
                model_id=model_id,
                start_time=start,
                end_time=end,
            )

            if matches:
                confusion = self._calculate_confusion_matrix(matches)
                daily_value = sum(
                    m.calculate_value(**confusion)
                    for m in self._metrics.values()
                )
                reports.append(daily_value)

        if len(reports) < 7:
            return {
                "model_id": model_id,
                "var": 0.0,
                "message": "Insufficient historical data",
            }

        # Calculate VaR
        values = np.array(reports)
        mean_value = np.mean(values)
        std_value = np.std(values)

        # Adjust for drift (higher drift = higher volatility)
        drift_multiplier = 1 + drift_score * 2
        adjusted_std = std_value * drift_multiplier

        # VaR calculation (parametric)
        z_score = 1.645 if confidence_level == 0.95 else 2.326  # 95% or 99%
        var = mean_value - (z_score * adjusted_std)

        return {
            "model_id": model_id,
            "mean_daily_value": float(mean_value),
            "std_daily_value": float(std_value),
            "drift_score": drift_score,
            "confidence_level": confidence_level,
            "value_at_risk": float(max(0, var)),
            "expected_shortfall": float(mean_value - var),
            "currency": self.default_currency,
        }

    def _calculate_confusion_matrix(
        self,
        matches: list[Any],
    ) -> dict[str, int]:
        """Calculate confusion matrix from matches.

        Args:
            matches: List of match results.

        Returns:
            Confusion matrix as dict.
        """
        tp = 0
        fp = 0
        fn = 0
        tn = 0

        for match in matches:
            predicted = match.predicted_value
            actual = match.actual_value

            # Handle binary classification
            if isinstance(predicted, bool):
                predicted = 1 if predicted else 0
            if isinstance(actual, bool):
                actual = 1 if actual else 0

            # Convert to binary if needed
            pred_positive = bool(predicted) if not isinstance(predicted, (int, float)) else predicted > 0.5
            actual_positive = bool(actual) if not isinstance(actual, (int, float)) else actual > 0.5

            if pred_positive and actual_positive:
                tp += 1
            elif pred_positive and not actual_positive:
                fp += 1
            elif not pred_positive and actual_positive:
                fn += 1
            else:
                tn += 1

        return {"tp": tp, "fp": fp, "fn": fn, "tn": tn}

    def _generate_recommendations(
        self,
        confusion: dict[str, int],
        opportunity_cost: float,
        efficiency: float,
    ) -> list[str]:
        """Generate recommendations based on impact analysis.

        Args:
            confusion: Confusion matrix.
            opportunity_cost: Total opportunity cost.
            efficiency: Efficiency ratio.

        Returns:
            List of recommendations.
        """
        recommendations = []

        total = sum(confusion.values())
        if total == 0:
            return ["Collect more prediction data to enable impact analysis."]

        # Efficiency-based recommendations
        if efficiency < 0.7:
            recommendations.append(
                f"Model efficiency is {efficiency:.1%}. Consider retraining or feature engineering."
            )

        # Error-type specific recommendations
        fp_rate = confusion["fp"] / (confusion["fp"] + confusion["tn"]) if (confusion["fp"] + confusion["tn"]) > 0 else 0
        fn_rate = confusion["fn"] / (confusion["fn"] + confusion["tp"]) if (confusion["fn"] + confusion["tp"]) > 0 else 0

        if fp_rate > 0.2:
            recommendations.append(
                f"False positive rate is {fp_rate:.1%}. Adjust decision threshold to reduce customer friction."
            )

        if fn_rate > 0.2:
            recommendations.append(
                f"False negative rate is {fn_rate:.1%}. Adjust threshold to catch more positive cases."
            )

        # Cost-based recommendations
        if opportunity_cost > 0:
            recommendations.append(
                f"Total opportunity cost: ${opportunity_cost:,.2f}. "
                f"Focus on reducing {'false negatives' if fn_rate > fp_rate else 'false positives'}."
            )

        return recommendations

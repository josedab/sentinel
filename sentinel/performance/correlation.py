"""Drift-performance correlation analysis.

This module provides analysis of correlations between
detected drift and model performance degradation.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)


class CorrelationStrength(str, Enum):
    """Strength of correlation."""

    STRONG = "strong"
    MODERATE = "moderate"
    WEAK = "weak"
    NONE = "none"


@dataclass
class CorrelationResult:
    """Result of correlation analysis.

    Attributes:
        correlation_coefficient: Pearson correlation coefficient.
        p_value: Statistical significance.
        strength: Qualitative strength.
        lag_hours: Time lag with best correlation.
    """

    correlation_coefficient: float
    p_value: float | None = None
    strength: CorrelationStrength = CorrelationStrength.NONE
    lag_hours: int = 0
    confidence_interval: tuple[float, float] | None = None

    @classmethod
    def from_coefficient(cls, coef: float, p_value: float | None = None) -> "CorrelationResult":
        """Create from correlation coefficient.

        Args:
            coef: Correlation coefficient.
            p_value: P-value for significance.

        Returns:
            Correlation result.
        """
        abs_coef = abs(coef)
        if abs_coef >= 0.7:
            strength = CorrelationStrength.STRONG
        elif abs_coef >= 0.4:
            strength = CorrelationStrength.MODERATE
        elif abs_coef >= 0.2:
            strength = CorrelationStrength.WEAK
        else:
            strength = CorrelationStrength.NONE

        return cls(
            correlation_coefficient=coef,
            p_value=p_value,
            strength=strength,
        )


@dataclass
class FeatureCorrelation:
    """Correlation for a specific feature.

    Attributes:
        feature_name: Name of the feature.
        drift_metric_correlation: Correlation with drift score.
        performance_impact: Impact on performance.
    """

    feature_name: str
    drift_score_mean: float
    performance_correlation: CorrelationResult
    contribution_percent: float = 0.0


@dataclass
class CorrelationAnalysis:
    """Complete correlation analysis.

    Attributes:
        model_id: Model identifier.
        overall_correlation: Overall drift-performance correlation.
        feature_correlations: Per-feature correlations.
        analysis_period: Time period analyzed.
        timestamp: Analysis timestamp.
    """

    model_id: str
    overall_correlation: CorrelationResult
    feature_correlations: list[FeatureCorrelation] = field(default_factory=list)
    metric_correlations: dict[str, CorrelationResult] = field(default_factory=dict)
    analysis_period_days: int = 7
    timestamp: datetime = field(default_factory=datetime.utcnow)
    insights: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "model_id": self.model_id,
            "overall_correlation": {
                "coefficient": self.overall_correlation.correlation_coefficient,
                "strength": self.overall_correlation.strength.value,
                "p_value": self.overall_correlation.p_value,
                "lag_hours": self.overall_correlation.lag_hours,
            },
            "feature_correlations": [
                {
                    "feature": fc.feature_name,
                    "drift_score_mean": fc.drift_score_mean,
                    "correlation": fc.performance_correlation.correlation_coefficient,
                    "contribution_percent": fc.contribution_percent,
                }
                for fc in self.feature_correlations
            ],
            "metric_correlations": {
                metric: {
                    "coefficient": corr.correlation_coefficient,
                    "strength": corr.strength.value,
                }
                for metric, corr in self.metric_correlations.items()
            },
            "insights": self.insights,
            "timestamp": self.timestamp.isoformat(),
        }


class DriftPerformanceCorrelator:
    """Analyzes correlations between drift and performance.

    Identifies how data drift affects model performance and
    which features contribute most to degradation.

    Example:
        ```python
        correlator = DriftPerformanceCorrelator(storage)

        # Analyze correlation
        analysis = await correlator.analyze(
            model_id="my-model",
            window_days=14,
        )

        # Get feature importance for drift impact
        important_features = await correlator.get_drift_impact_features(
            model_id="my-model",
            top_k=5,
        )
        ```
    """

    def __init__(
        self,
        storage: Any,
        performance_calculator: Any | None = None,
    ) -> None:
        """Initialize correlator.

        Args:
            storage: Storage backend.
            performance_calculator: Optional performance calculator.
        """
        self.storage = storage
        self.performance_calculator = performance_calculator

    async def analyze(
        self,
        model_id: str,
        window_days: int = 7,
        granularity_hours: int = 1,
        performance_metric: str = "accuracy",
    ) -> CorrelationAnalysis:
        """Perform correlation analysis.

        Args:
            model_id: Model identifier.
            window_days: Analysis window in days.
            granularity_hours: Data point granularity.
            performance_metric: Performance metric to correlate.

        Returns:
            Correlation analysis result.
        """
        end = datetime.utcnow()
        start = end - timedelta(days=window_days)

        # Get time series data
        drift_series = await self._get_drift_time_series(
            model_id, start, end, granularity_hours
        )
        performance_series = await self._get_performance_time_series(
            model_id, start, end, granularity_hours, performance_metric
        )

        # Align time series
        aligned_drift, aligned_performance = self._align_series(
            drift_series, performance_series
        )

        # Calculate overall correlation
        overall_correlation = self._calculate_correlation(
            aligned_drift, aligned_performance
        )

        # Find optimal lag
        lag_hours, lagged_correlation = await self._find_optimal_lag(
            drift_series, performance_series, max_lag_hours=24
        )
        overall_correlation.lag_hours = lag_hours

        # Analyze per-feature correlations
        feature_correlations = await self._analyze_feature_correlations(
            model_id, start, end, performance_metric
        )

        # Analyze correlation with multiple metrics
        metric_correlations = await self._analyze_metric_correlations(
            model_id, start, end, aligned_drift
        )

        # Generate insights
        insights = self._generate_insights(
            overall_correlation,
            feature_correlations,
            metric_correlations,
        )

        return CorrelationAnalysis(
            model_id=model_id,
            overall_correlation=overall_correlation,
            feature_correlations=feature_correlations,
            metric_correlations=metric_correlations,
            analysis_period_days=window_days,
            insights=insights,
        )

    async def get_drift_impact_features(
        self,
        model_id: str,
        top_k: int = 5,
        window_days: int = 7,
    ) -> list[FeatureCorrelation]:
        """Get features with highest drift impact on performance.

        Args:
            model_id: Model identifier.
            top_k: Number of top features to return.
            window_days: Analysis window.

        Returns:
            List of feature correlations sorted by impact.
        """
        analysis = await self.analyze(model_id, window_days=window_days)

        # Sort by correlation strength
        sorted_features = sorted(
            analysis.feature_correlations,
            key=lambda f: abs(f.performance_correlation.correlation_coefficient),
            reverse=True,
        )

        return sorted_features[:top_k]

    async def predict_performance_impact(
        self,
        model_id: str,
        drift_score: float,
    ) -> dict[str, Any]:
        """Predict performance impact from drift score.

        Args:
            model_id: Model identifier.
            drift_score: Current drift score.

        Returns:
            Predicted impact.
        """
        # Get historical correlation
        analysis = await self.analyze(model_id, window_days=14)
        coef = analysis.overall_correlation.correlation_coefficient

        # Simple linear prediction
        # Negative correlation means high drift = low performance
        if analysis.overall_correlation.strength == CorrelationStrength.NONE:
            return {
                "predicted_impact": "unknown",
                "confidence": "low",
                "reason": "Insufficient correlation data",
            }

        # Estimate performance change
        base_performance = await self._get_baseline_performance(model_id)
        predicted_change = coef * drift_score * 0.5  # Scaled estimate

        severity = "low"
        if abs(predicted_change) > 0.1:
            severity = "high"
        elif abs(predicted_change) > 0.05:
            severity = "medium"

        return {
            "drift_score": drift_score,
            "correlation_coefficient": coef,
            "predicted_performance_change": predicted_change,
            "severity": severity,
            "confidence": analysis.overall_correlation.strength.value,
            "lag_hours": analysis.overall_correlation.lag_hours,
        }

    async def _get_drift_time_series(
        self,
        model_id: str,
        start: datetime,
        end: datetime,
        granularity_hours: int,
    ) -> list[tuple[datetime, float]]:
        """Get drift score time series."""
        reports = await self.storage.get_drift_reports(
            model_id=model_id,
            start_time=start,
            end_time=end,
        )

        # Aggregate by time bucket
        buckets: dict[datetime, list[float]] = {}
        for report in reports:
            bucket = self._get_time_bucket(report.timestamp, granularity_hours)
            if bucket not in buckets:
                buckets[bucket] = []
            buckets[bucket].append(report.overall_score)

        return [
            (bucket, np.mean(scores))
            for bucket, scores in sorted(buckets.items())
        ]

    async def _get_performance_time_series(
        self,
        model_id: str,
        start: datetime,
        end: datetime,
        granularity_hours: int,
        metric: str,
    ) -> list[tuple[datetime, float]]:
        """Get performance metric time series."""
        series = []
        current = start

        while current < end:
            period_end = current + timedelta(hours=granularity_hours)

            # Get matches for this period
            matches = await self.storage.get_matches(
                model_id=model_id,
                start_time=current,
                end_time=period_end,
            )

            if matches:
                # Calculate metric
                value = self._calculate_metric(matches, metric)
                if value is not None:
                    series.append((current, value))

            current = period_end

        return series

    def _align_series(
        self,
        series_a: list[tuple[datetime, float]],
        series_b: list[tuple[datetime, float]],
    ) -> tuple[list[float], list[float]]:
        """Align two time series by timestamp."""
        # Convert to dicts
        dict_a = {ts: val for ts, val in series_a}
        dict_b = {ts: val for ts, val in series_b}

        # Find common timestamps
        common = set(dict_a.keys()) & set(dict_b.keys())

        # Extract aligned values
        aligned_a = [dict_a[ts] for ts in sorted(common)]
        aligned_b = [dict_b[ts] for ts in sorted(common)]

        return aligned_a, aligned_b

    def _calculate_correlation(
        self,
        values_a: list[float],
        values_b: list[float],
    ) -> CorrelationResult:
        """Calculate Pearson correlation."""
        if len(values_a) < 3 or len(values_b) < 3:
            return CorrelationResult(
                correlation_coefficient=0.0,
                strength=CorrelationStrength.NONE,
            )

        try:
            arr_a = np.array(values_a)
            arr_b = np.array(values_b)

            # Calculate correlation
            coef = np.corrcoef(arr_a, arr_b)[0, 1]

            # Handle NaN
            if np.isnan(coef):
                return CorrelationResult(
                    correlation_coefficient=0.0,
                    strength=CorrelationStrength.NONE,
                )

            # Calculate p-value (simplified)
            n = len(values_a)
            if abs(coef) < 1:
                t_stat = coef * np.sqrt(n - 2) / np.sqrt(1 - coef**2)
                # Approximate p-value
                p_value = 2 * (1 - min(0.9999, abs(t_stat) / (abs(t_stat) + n)))
            else:
                p_value = 0.0

            return CorrelationResult.from_coefficient(float(coef), float(p_value))

        except Exception as e:
            logger.warning(f"Error calculating correlation: {e}")
            return CorrelationResult(
                correlation_coefficient=0.0,
                strength=CorrelationStrength.NONE,
            )

    async def _find_optimal_lag(
        self,
        drift_series: list[tuple[datetime, float]],
        performance_series: list[tuple[datetime, float]],
        max_lag_hours: int = 24,
    ) -> tuple[int, CorrelationResult]:
        """Find time lag with best correlation."""
        best_lag = 0
        best_correlation = CorrelationResult(
            correlation_coefficient=0.0,
            strength=CorrelationStrength.NONE,
        )

        # Try different lags
        for lag in range(0, max_lag_hours + 1):
            # Shift performance series by lag
            shifted = [
                (ts + timedelta(hours=lag), val)
                for ts, val in performance_series
            ]

            aligned_drift, aligned_perf = self._align_series(drift_series, shifted)
            corr = self._calculate_correlation(aligned_drift, aligned_perf)

            if abs(corr.correlation_coefficient) > abs(best_correlation.correlation_coefficient):
                best_lag = lag
                best_correlation = corr

        best_correlation.lag_hours = best_lag
        return best_lag, best_correlation

    async def _analyze_feature_correlations(
        self,
        model_id: str,
        start: datetime,
        end: datetime,
        performance_metric: str,
    ) -> list[FeatureCorrelation]:
        """Analyze per-feature correlations."""
        # Get feature drift reports
        reports = await self.storage.get_drift_reports(
            model_id=model_id,
            start_time=start,
            end_time=end,
        )

        if not reports:
            return []

        # Aggregate feature drift scores
        feature_drifts: dict[str, list[float]] = {}
        for report in reports:
            for fr in report.feature_reports:
                if fr.feature_name not in feature_drifts:
                    feature_drifts[fr.feature_name] = []
                feature_drifts[fr.feature_name].append(fr.drift_score)

        # Get performance time series
        perf_series = await self._get_performance_time_series(
            model_id, start, end, 1, performance_metric
        )
        _, perf_values = zip(*perf_series) if perf_series else ([], [])

        correlations = []
        total_contribution = 0.0

        for feature_name, drift_scores in feature_drifts.items():
            # Align lengths
            min_len = min(len(drift_scores), len(perf_values))
            if min_len < 3:
                continue

            correlation = self._calculate_correlation(
                drift_scores[:min_len],
                list(perf_values)[:min_len],
            )

            contribution = abs(correlation.correlation_coefficient) * np.mean(drift_scores)
            total_contribution += contribution

            correlations.append(FeatureCorrelation(
                feature_name=feature_name,
                drift_score_mean=float(np.mean(drift_scores)),
                performance_correlation=correlation,
                contribution_percent=contribution,
            ))

        # Normalize contributions
        if total_contribution > 0:
            for fc in correlations:
                fc.contribution_percent = (fc.contribution_percent / total_contribution) * 100

        return correlations

    async def _analyze_metric_correlations(
        self,
        model_id: str,
        start: datetime,
        end: datetime,
        drift_values: list[float],
    ) -> dict[str, CorrelationResult]:
        """Analyze correlations with multiple performance metrics."""
        metrics = ["accuracy", "precision", "recall", "f1_score"]
        correlations = {}

        for metric in metrics:
            perf_series = await self._get_performance_time_series(
                model_id, start, end, 1, metric
            )

            if len(perf_series) >= 3:
                _, perf_values = zip(*perf_series)
                min_len = min(len(drift_values), len(perf_values))

                if min_len >= 3:
                    corr = self._calculate_correlation(
                        drift_values[:min_len],
                        list(perf_values)[:min_len],
                    )
                    correlations[metric] = corr

        return correlations

    def _generate_insights(
        self,
        overall: CorrelationResult,
        features: list[FeatureCorrelation],
        metrics: dict[str, CorrelationResult],
    ) -> list[str]:
        """Generate human-readable insights."""
        insights = []

        # Overall correlation insight
        if overall.strength == CorrelationStrength.STRONG:
            direction = "negative" if overall.correlation_coefficient < 0 else "positive"
            insights.append(
                f"Strong {direction} correlation ({overall.correlation_coefficient:.2f}) "
                f"between drift and performance detected."
            )
            if overall.lag_hours > 0:
                insights.append(
                    f"Performance impact typically occurs {overall.lag_hours} hours after drift detection."
                )
        elif overall.strength == CorrelationStrength.MODERATE:
            insights.append(
                "Moderate correlation between drift and performance detected. "
                "Consider increasing monitoring frequency."
            )
        elif overall.strength == CorrelationStrength.WEAK:
            insights.append(
                "Weak correlation detected. Model appears resilient to data drift, "
                "but continue monitoring."
            )
        else:
            insights.append(
                "No significant correlation between drift and performance found. "
                "Either insufficient data or model is very robust."
            )

        # Feature insights
        high_impact_features = [
            f for f in features
            if f.performance_correlation.strength in [CorrelationStrength.STRONG, CorrelationStrength.MODERATE]
        ]

        if high_impact_features:
            top_feature = max(
                high_impact_features,
                key=lambda f: abs(f.performance_correlation.correlation_coefficient)
            )
            insights.append(
                f"Feature '{top_feature.feature_name}' has highest drift impact "
                f"(correlation: {top_feature.performance_correlation.correlation_coefficient:.2f})."
            )

        # Metric-specific insights
        if "precision" in metrics and "recall" in metrics:
            prec_corr = metrics["precision"].correlation_coefficient
            recall_corr = metrics["recall"].correlation_coefficient

            if abs(prec_corr) > abs(recall_corr) + 0.2:
                insights.append(
                    "Drift affects precision more than recall. "
                    "Watch for false positives during drift periods."
                )
            elif abs(recall_corr) > abs(prec_corr) + 0.2:
                insights.append(
                    "Drift affects recall more than precision. "
                    "Watch for false negatives during drift periods."
                )

        return insights

    def _get_time_bucket(self, timestamp: datetime, granularity_hours: int) -> datetime:
        """Get time bucket for timestamp."""
        return timestamp.replace(
            minute=0,
            second=0,
            microsecond=0,
            hour=(timestamp.hour // granularity_hours) * granularity_hours,
        )

    def _calculate_metric(self, matches: list[Any], metric: str) -> float | None:
        """Calculate a metric from matches."""
        if not matches:
            return None

        if metric == "accuracy":
            correct = sum(1 for m in matches if m.is_correct)
            return correct / len(matches)

        # Add more metrics as needed
        return None

    async def _get_baseline_performance(self, model_id: str) -> float:
        """Get baseline performance for a model."""
        # Get recent performance
        end = datetime.utcnow()
        start = end - timedelta(days=30)

        matches = await self.storage.get_matches(
            model_id=model_id,
            start_time=start,
            end_time=end,
        )

        if matches:
            correct = sum(1 for m in matches if m.is_correct)
            return correct / len(matches)

        return 0.5  # Default baseline

"""Drift attribution analysis for Sentinel.

This module provides tools for attributing drift to specific
features and understanding their contributions to overall drift.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)


class DriftContributionType(str, Enum):
    """Type of drift contribution."""

    DISTRIBUTION_SHIFT = "distribution_shift"
    RANGE_EXPANSION = "range_expansion"
    NULL_INCREASE = "null_increase"
    CATEGORY_CHANGE = "category_change"
    OUTLIER_INCREASE = "outlier_increase"


@dataclass
class FeatureDriftContribution:
    """Contribution of a feature to overall drift.

    Attributes:
        feature_name: Name of the feature.
        drift_score: Individual drift score.
        contribution_percent: Percentage of total drift.
        contribution_type: Type of drift observed.
        reference_stats: Statistics from reference period.
        current_stats: Statistics from current period.
    """

    feature_name: str
    drift_score: float
    contribution_percent: float
    contribution_type: DriftContributionType | None = None
    reference_stats: dict[str, Any] = field(default_factory=dict)
    current_stats: dict[str, Any] = field(default_factory=dict)
    change_summary: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "feature": self.feature_name,
            "drift_score": self.drift_score,
            "contribution_percent": self.contribution_percent,
            "contribution_type": self.contribution_type.value if self.contribution_type else None,
            "reference_stats": self.reference_stats,
            "current_stats": self.current_stats,
            "change_summary": self.change_summary,
        }


@dataclass
class DriftAttribution:
    """Complete drift attribution analysis.

    Attributes:
        model_id: Model identifier.
        overall_drift_score: Total drift score.
        feature_contributions: Per-feature contributions.
        top_contributors: Top contributing features.
        timestamp: Analysis timestamp.
    """

    model_id: str
    overall_drift_score: float
    feature_contributions: list[FeatureDriftContribution] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    analysis_window_hours: int = 24
    recommendations: list[str] = field(default_factory=list)

    @property
    def top_contributors(self) -> list[FeatureDriftContribution]:
        """Get features sorted by contribution."""
        return sorted(
            self.feature_contributions,
            key=lambda f: f.contribution_percent,
            reverse=True,
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "model_id": self.model_id,
            "overall_drift_score": self.overall_drift_score,
            "feature_contributions": [f.to_dict() for f in self.feature_contributions],
            "top_contributors": [f.feature_name for f in self.top_contributors[:5]],
            "timestamp": self.timestamp.isoformat(),
            "recommendations": self.recommendations,
        }


class DriftAttributor:
    """Analyzes and attributes drift to features.

    Identifies which features contribute most to detected drift
    and characterizes the nature of each feature's drift.

    Example:
        ```python
        attributor = DriftAttributor(storage)

        # Analyze drift attribution
        attribution = await attributor.analyze(
            model_id="my-model",
            window_hours=24,
        )

        # Get top drifting features
        top_features = attribution.top_contributors[:5]
        ```
    """

    def __init__(
        self,
        storage: Any,
        drift_detector: Any | None = None,
    ) -> None:
        """Initialize drift attributor.

        Args:
            storage: Storage backend.
            drift_detector: Optional drift detector.
        """
        self.storage = storage
        self.drift_detector = drift_detector

    async def analyze(
        self,
        model_id: str,
        window_hours: int = 24,
        reference_data: Any = None,
        current_data: Any = None,
    ) -> DriftAttribution:
        """Analyze drift attribution.

        Args:
            model_id: Model identifier.
            window_hours: Analysis window.
            reference_data: Optional reference data.
            current_data: Optional current data.

        Returns:
            Drift attribution analysis.
        """
        # Get latest drift report
        report = await self.storage.get_latest_drift_report(model_id)

        if not report:
            return DriftAttribution(
                model_id=model_id,
                overall_drift_score=0.0,
                analysis_window_hours=window_hours,
            )

        # Calculate total contribution
        total_weighted_drift = sum(
            fr.drift_score for fr in report.feature_reports
        )

        if total_weighted_drift == 0:
            total_weighted_drift = 1  # Avoid division by zero

        # Analyze each feature
        contributions = []
        for fr in report.feature_reports:
            contribution = await self._analyze_feature(
                model_id=model_id,
                feature_name=fr.feature_name,
                drift_score=fr.drift_score,
                total_drift=total_weighted_drift,
                window_hours=window_hours,
            )
            contributions.append(contribution)

        # Generate recommendations
        recommendations = self._generate_recommendations(contributions)

        return DriftAttribution(
            model_id=model_id,
            overall_drift_score=report.overall_score,
            feature_contributions=contributions,
            analysis_window_hours=window_hours,
            recommendations=recommendations,
        )

    async def compare_periods(
        self,
        model_id: str,
        period1_start: datetime,
        period1_end: datetime,
        period2_start: datetime,
        period2_end: datetime,
    ) -> dict[str, Any]:
        """Compare drift between two time periods.

        Args:
            model_id: Model identifier.
            period1_start: Start of first period.
            period1_end: End of first period.
            period2_start: Start of second period.
            period2_end: End of second period.

        Returns:
            Period comparison.
        """
        # Get drift reports for both periods
        reports1 = await self.storage.get_drift_reports(
            model_id=model_id,
            start_time=period1_start,
            end_time=period1_end,
        )

        reports2 = await self.storage.get_drift_reports(
            model_id=model_id,
            start_time=period2_start,
            end_time=period2_end,
        )

        # Calculate average scores
        def avg_score(reports: list[Any]) -> float:
            if not reports:
                return 0.0
            return sum(r.overall_score for r in reports) / len(reports)

        period1_score = avg_score(reports1)
        period2_score = avg_score(reports2)

        # Compare feature-level drift
        feature_changes = {}

        if reports1 and reports2:
            # Get average per-feature scores
            for report in reports1:
                for fr in report.feature_reports:
                    if fr.feature_name not in feature_changes:
                        feature_changes[fr.feature_name] = {
                            "period1_scores": [],
                            "period2_scores": [],
                        }
                    feature_changes[fr.feature_name]["period1_scores"].append(fr.drift_score)

            for report in reports2:
                for fr in report.feature_reports:
                    if fr.feature_name in feature_changes:
                        feature_changes[fr.feature_name]["period2_scores"].append(fr.drift_score)

            # Calculate changes
            for feature, scores in feature_changes.items():
                p1_avg = np.mean(scores["period1_scores"]) if scores["period1_scores"] else 0
                p2_avg = np.mean(scores["period2_scores"]) if scores["period2_scores"] else 0
                scores["period1_avg"] = float(p1_avg)
                scores["period2_avg"] = float(p2_avg)
                scores["change"] = float(p2_avg - p1_avg)
                scores["change_percent"] = (
                    float((p2_avg - p1_avg) / p1_avg * 100) if p1_avg > 0 else 0
                )

        return {
            "model_id": model_id,
            "period1": {
                "start": period1_start.isoformat(),
                "end": period1_end.isoformat(),
                "avg_drift_score": period1_score,
                "report_count": len(reports1),
            },
            "period2": {
                "start": period2_start.isoformat(),
                "end": period2_end.isoformat(),
                "avg_drift_score": period2_score,
                "report_count": len(reports2),
            },
            "score_change": period2_score - period1_score,
            "feature_changes": {
                f: {
                    "period1_avg": v["period1_avg"],
                    "period2_avg": v["period2_avg"],
                    "change": v["change"],
                    "change_percent": v["change_percent"],
                }
                for f, v in feature_changes.items()
            },
        }

    async def get_drift_timeline(
        self,
        model_id: str,
        feature_name: str,
        window_days: int = 7,
        granularity_hours: int = 1,
    ) -> list[dict[str, Any]]:
        """Get drift timeline for a specific feature.

        Args:
            model_id: Model identifier.
            feature_name: Feature name.
            window_days: Time window.
            granularity_hours: Granularity.

        Returns:
            Timeline of drift scores.
        """
        end = datetime.utcnow()
        start = end - timedelta(days=window_days)

        reports = await self.storage.get_drift_reports(
            model_id=model_id,
            start_time=start,
            end_time=end,
        )

        timeline = []
        for report in reports:
            for fr in report.feature_reports:
                if fr.feature_name == feature_name:
                    timeline.append({
                        "timestamp": report.timestamp.isoformat(),
                        "drift_score": fr.drift_score,
                        "drift_detected": fr.drift_detected,
                        "method": fr.method,
                    })
                    break

        return timeline

    async def _analyze_feature(
        self,
        model_id: str,
        feature_name: str,
        drift_score: float,
        total_drift: float,
        window_hours: int,
    ) -> FeatureDriftContribution:
        """Analyze a single feature's drift contribution."""
        contribution_percent = (drift_score / total_drift) * 100

        # Get feature statistics
        ref_stats = await self._get_feature_stats(model_id, feature_name, "reference")
        cur_stats = await self._get_feature_stats(model_id, feature_name, "current")

        # Determine contribution type
        contribution_type = self._classify_drift_type(ref_stats, cur_stats)

        # Generate change summary
        change_summary = self._generate_change_summary(
            feature_name, ref_stats, cur_stats, contribution_type
        )

        return FeatureDriftContribution(
            feature_name=feature_name,
            drift_score=drift_score,
            contribution_percent=contribution_percent,
            contribution_type=contribution_type,
            reference_stats=ref_stats,
            current_stats=cur_stats,
            change_summary=change_summary,
        )

    async def _get_feature_stats(
        self,
        model_id: str,
        feature_name: str,
        period: str,
    ) -> dict[str, Any]:
        """Get statistics for a feature."""
        # This would typically come from storage
        # For now, return placeholder structure
        return {
            "mean": 0.0,
            "std": 1.0,
            "min": 0.0,
            "max": 1.0,
            "null_rate": 0.0,
            "percentiles": {"25": 0.25, "50": 0.5, "75": 0.75},
        }

    def _classify_drift_type(
        self,
        ref_stats: dict[str, Any],
        cur_stats: dict[str, Any],
    ) -> DriftContributionType:
        """Classify the type of drift observed."""
        # Check for null rate increase
        if cur_stats.get("null_rate", 0) > ref_stats.get("null_rate", 0) + 0.05:
            return DriftContributionType.NULL_INCREASE

        # Check for range expansion
        ref_range = ref_stats.get("max", 0) - ref_stats.get("min", 0)
        cur_range = cur_stats.get("max", 0) - cur_stats.get("min", 0)
        if cur_range > ref_range * 1.5:
            return DriftContributionType.RANGE_EXPANSION

        # Check for distribution shift
        mean_change = abs(cur_stats.get("mean", 0) - ref_stats.get("mean", 0))
        ref_std = ref_stats.get("std", 1)
        if mean_change > ref_std:
            return DriftContributionType.DISTRIBUTION_SHIFT

        return DriftContributionType.DISTRIBUTION_SHIFT  # Default

    def _generate_change_summary(
        self,
        feature_name: str,
        ref_stats: dict[str, Any],
        cur_stats: dict[str, Any],
        drift_type: DriftContributionType,
    ) -> str:
        """Generate human-readable change summary."""
        summaries = {
            DriftContributionType.DISTRIBUTION_SHIFT: (
                f"{feature_name}: Mean shifted from {ref_stats.get('mean', 'N/A'):.2f} "
                f"to {cur_stats.get('mean', 'N/A'):.2f}"
            ),
            DriftContributionType.RANGE_EXPANSION: (
                f"{feature_name}: Range expanded significantly"
            ),
            DriftContributionType.NULL_INCREASE: (
                f"{feature_name}: Null rate increased from "
                f"{ref_stats.get('null_rate', 0):.1%} to {cur_stats.get('null_rate', 0):.1%}"
            ),
            DriftContributionType.CATEGORY_CHANGE: (
                f"{feature_name}: Category distribution changed"
            ),
            DriftContributionType.OUTLIER_INCREASE: (
                f"{feature_name}: Outlier frequency increased"
            ),
        }
        return summaries.get(drift_type, f"{feature_name}: Distribution changed")

    def _generate_recommendations(
        self,
        contributions: list[FeatureDriftContribution],
    ) -> list[str]:
        """Generate recommendations based on attribution."""
        recommendations = []

        # Sort by contribution
        sorted_contribs = sorted(
            contributions,
            key=lambda c: c.contribution_percent,
            reverse=True,
        )

        # Top contributor recommendations
        if sorted_contribs:
            top = sorted_contribs[0]
            if top.contribution_percent > 50:
                recommendations.append(
                    f"Feature '{top.feature_name}' accounts for {top.contribution_percent:.1f}% "
                    f"of drift. Focus investigation on this feature's data pipeline."
                )

            # Null rate recommendations
            null_issues = [
                c for c in sorted_contribs
                if c.contribution_type == DriftContributionType.NULL_INCREASE
            ]
            if null_issues:
                features = ", ".join(c.feature_name for c in null_issues[:3])
                recommendations.append(
                    f"Increased null rates detected in: {features}. "
                    f"Check upstream data sources."
                )

            # Range expansion recommendations
            range_issues = [
                c for c in sorted_contribs
                if c.contribution_type == DriftContributionType.RANGE_EXPANSION
            ]
            if range_issues:
                features = ", ".join(c.feature_name for c in range_issues[:3])
                recommendations.append(
                    f"Feature ranges expanded for: {features}. "
                    f"May indicate data quality issues or genuine distribution shift."
                )

        return recommendations

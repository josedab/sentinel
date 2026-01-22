"""Root cause analysis for drift and performance issues.

This module provides automated root cause detection and
analysis for model degradation.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any

logger = logging.getLogger(__name__)


class RootCauseCategory(str, Enum):
    """Categories of root causes."""

    DATA_QUALITY = "data_quality"
    FEATURE_ENGINEERING = "feature_engineering"
    DATA_PIPELINE = "data_pipeline"
    CONCEPT_DRIFT = "concept_drift"
    COVARIATE_SHIFT = "covariate_shift"
    EXTERNAL_FACTOR = "external_factor"
    MODEL_DEGRADATION = "model_degradation"
    INFRASTRUCTURE = "infrastructure"
    UNKNOWN = "unknown"


class ConfidenceLevel(str, Enum):
    """Confidence level in root cause."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass
class RootCause:
    """Identified root cause.

    Attributes:
        cause_id: Unique identifier.
        category: Category of root cause.
        description: Human-readable description.
        confidence: Confidence level.
        evidence: Supporting evidence.
    """

    cause_id: str
    category: RootCauseCategory
    description: str
    confidence: ConfidenceLevel = ConfidenceLevel.MEDIUM
    evidence: list[str] = field(default_factory=list)
    affected_features: list[str] = field(default_factory=list)
    suggested_actions: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "cause_id": self.cause_id,
            "category": self.category.value,
            "description": self.description,
            "confidence": self.confidence.value,
            "evidence": self.evidence,
            "affected_features": self.affected_features,
            "suggested_actions": self.suggested_actions,
        }


@dataclass
class RootCauseReport:
    """Complete root cause analysis report.

    Attributes:
        model_id: Model identifier.
        primary_cause: Most likely root cause.
        secondary_causes: Other possible causes.
        analysis_summary: High-level summary.
        timestamp: Analysis timestamp.
    """

    model_id: str
    primary_cause: RootCause | None = None
    secondary_causes: list[RootCause] = field(default_factory=list)
    analysis_summary: str = ""
    timestamp: datetime = field(default_factory=datetime.utcnow)
    analysis_period_hours: int = 24
    overall_recommendations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "model_id": self.model_id,
            "primary_cause": self.primary_cause.to_dict() if self.primary_cause else None,
            "secondary_causes": [c.to_dict() for c in self.secondary_causes],
            "analysis_summary": self.analysis_summary,
            "timestamp": self.timestamp.isoformat(),
            "recommendations": self.overall_recommendations,
        }


class RootCauseAnalyzer:
    """Analyzes and identifies root causes of drift and degradation.

    Uses multiple signals to identify the underlying causes
    of model performance issues.

    Example:
        ```python
        analyzer = RootCauseAnalyzer(storage)

        # Analyze root causes
        report = await analyzer.analyze(
            model_id="my-model",
            window_hours=48,
        )

        # Get primary cause
        print(report.primary_cause.description)
        ```
    """

    def __init__(
        self,
        storage: Any,
        drift_attributor: Any | None = None,
        performance_correlator: Any | None = None,
    ) -> None:
        """Initialize root cause analyzer.

        Args:
            storage: Storage backend.
            drift_attributor: Optional drift attributor.
            performance_correlator: Optional performance correlator.
        """
        self.storage = storage
        self.drift_attributor = drift_attributor
        self.performance_correlator = performance_correlator

    async def analyze(
        self,
        model_id: str,
        window_hours: int = 24,
        trigger_event: dict[str, Any] | None = None,
    ) -> RootCauseReport:
        """Perform root cause analysis.

        Args:
            model_id: Model identifier.
            window_hours: Analysis window.
            trigger_event: Optional triggering event (alert, drift report).

        Returns:
            Root cause analysis report.
        """
        from uuid import uuid4

        causes: list[RootCause] = []

        # Gather evidence from multiple sources
        drift_evidence = await self._analyze_drift_patterns(model_id, window_hours)
        data_quality_evidence = await self._analyze_data_quality(model_id, window_hours)
        performance_evidence = await self._analyze_performance_patterns(model_id, window_hours)
        temporal_evidence = await self._analyze_temporal_patterns(model_id, window_hours)

        # Check for data quality issues
        if data_quality_evidence.get("has_issues", False):
            causes.append(RootCause(
                cause_id=str(uuid4()),
                category=RootCauseCategory.DATA_QUALITY,
                description=data_quality_evidence.get("description", "Data quality issues detected"),
                confidence=ConfidenceLevel.HIGH if data_quality_evidence.get("severity") == "high" else ConfidenceLevel.MEDIUM,
                evidence=data_quality_evidence.get("evidence", []),
                affected_features=data_quality_evidence.get("affected_features", []),
                suggested_actions=[
                    "Review data pipeline for recent changes",
                    "Validate upstream data sources",
                    "Check for schema changes",
                ],
            ))

        # Check for covariate shift
        if drift_evidence.get("is_covariate_shift", False):
            causes.append(RootCause(
                cause_id=str(uuid4()),
                category=RootCauseCategory.COVARIATE_SHIFT,
                description="Input feature distributions have shifted significantly",
                confidence=ConfidenceLevel.HIGH if drift_evidence.get("drift_score", 0) > 0.3 else ConfidenceLevel.MEDIUM,
                evidence=drift_evidence.get("evidence", []),
                affected_features=drift_evidence.get("top_features", []),
                suggested_actions=[
                    "Update reference data with recent samples",
                    "Consider retraining model with new data",
                    "Review feature engineering pipeline",
                ],
            ))

        # Check for concept drift (performance degradation without covariate shift)
        if (
            performance_evidence.get("has_degradation", False)
            and not drift_evidence.get("is_covariate_shift", False)
        ):
            causes.append(RootCause(
                cause_id=str(uuid4()),
                category=RootCauseCategory.CONCEPT_DRIFT,
                description="Model performance degraded without significant input drift",
                confidence=ConfidenceLevel.MEDIUM,
                evidence=performance_evidence.get("evidence", []),
                suggested_actions=[
                    "Investigate relationship between features and target",
                    "Consider model retraining with recent labeled data",
                    "Review if business logic or target definition changed",
                ],
            ))

        # Check for temporal patterns
        if temporal_evidence.get("has_pattern", False):
            pattern_type = temporal_evidence.get("pattern_type", "unknown")
            causes.append(RootCause(
                cause_id=str(uuid4()),
                category=RootCauseCategory.EXTERNAL_FACTOR,
                description=f"Temporal pattern detected: {pattern_type}",
                confidence=ConfidenceLevel.MEDIUM,
                evidence=temporal_evidence.get("evidence", []),
                suggested_actions=[
                    f"Consider adding temporal features for {pattern_type}",
                    "Review for seasonality in training data",
                    "Check for external events affecting data",
                ],
            ))

        # Check for pipeline issues
        pipeline_evidence = await self._analyze_pipeline_health(model_id, window_hours)
        if pipeline_evidence.get("has_issues", False):
            causes.append(RootCause(
                cause_id=str(uuid4()),
                category=RootCauseCategory.DATA_PIPELINE,
                description=pipeline_evidence.get("description", "Data pipeline issues detected"),
                confidence=ConfidenceLevel.MEDIUM,
                evidence=pipeline_evidence.get("evidence", []),
                suggested_actions=[
                    "Review recent pipeline changes",
                    "Check data freshness and latency",
                    "Validate data transformations",
                ],
            ))

        # If no causes found, create unknown cause
        if not causes:
            causes.append(RootCause(
                cause_id=str(uuid4()),
                category=RootCauseCategory.UNKNOWN,
                description="Unable to determine specific root cause",
                confidence=ConfidenceLevel.LOW,
                suggested_actions=[
                    "Collect more monitoring data",
                    "Review recent changes manually",
                    "Consider adding more monitoring signals",
                ],
            ))

        # Sort by confidence
        causes.sort(key=lambda c: (
            0 if c.confidence == ConfidenceLevel.HIGH else
            1 if c.confidence == ConfidenceLevel.MEDIUM else 2
        ))

        primary = causes[0] if causes else None
        secondary = causes[1:] if len(causes) > 1 else []

        # Generate summary
        summary = self._generate_summary(primary, secondary, model_id)

        # Generate overall recommendations
        recommendations = self._generate_overall_recommendations(causes)

        return RootCauseReport(
            model_id=model_id,
            primary_cause=primary,
            secondary_causes=secondary,
            analysis_summary=summary,
            analysis_period_hours=window_hours,
            overall_recommendations=recommendations,
        )

    async def investigate_feature(
        self,
        model_id: str,
        feature_name: str,
        window_hours: int = 48,
    ) -> dict[str, Any]:
        """Deep investigation of a specific feature.

        Args:
            model_id: Model identifier.
            feature_name: Feature to investigate.
            window_hours: Analysis window.

        Returns:
            Feature investigation report.
        """
        end = datetime.utcnow()
        start = end - timedelta(hours=window_hours)

        # Get feature statistics over time
        stats_timeline = await self._get_feature_stats_timeline(
            model_id, feature_name, start, end
        )

        # Detect anomalies
        anomalies = self._detect_stat_anomalies(stats_timeline)

        # Correlate with drift
        drift_correlation = await self._correlate_feature_with_drift(
            model_id, feature_name, start, end
        )

        # Generate findings
        findings = []

        if anomalies:
            findings.append({
                "type": "anomaly",
                "description": f"Statistical anomalies detected in {feature_name}",
                "details": anomalies,
            })

        if drift_correlation.get("is_significant", False):
            findings.append({
                "type": "drift_correlation",
                "description": f"Feature {feature_name} strongly correlates with overall drift",
                "correlation": drift_correlation.get("coefficient", 0),
            })

        return {
            "model_id": model_id,
            "feature_name": feature_name,
            "analysis_period": {
                "start": start.isoformat(),
                "end": end.isoformat(),
            },
            "findings": findings,
            "stats_timeline": stats_timeline,
            "recommendations": self._feature_recommendations(findings),
        }

    async def _analyze_drift_patterns(
        self,
        model_id: str,
        window_hours: int,
    ) -> dict[str, Any]:
        """Analyze drift patterns for root cause clues."""
        end = datetime.utcnow()
        start = end - timedelta(hours=window_hours)

        reports = await self.storage.get_drift_reports(
            model_id=model_id,
            start_time=start,
            end_time=end,
        )

        if not reports:
            return {"is_covariate_shift": False, "drift_score": 0.0}

        # Calculate average drift
        avg_score = sum(r.overall_score for r in reports) / len(reports)

        # Identify top drifting features
        feature_scores: dict[str, list[float]] = {}
        for report in reports:
            for fr in report.feature_reports:
                if fr.feature_name not in feature_scores:
                    feature_scores[fr.feature_name] = []
                feature_scores[fr.feature_name].append(fr.drift_score)

        top_features = sorted(
            [
                (name, sum(scores) / len(scores))
                for name, scores in feature_scores.items()
            ],
            key=lambda x: x[1],
            reverse=True,
        )[:5]

        evidence = []
        if avg_score > 0.2:
            evidence.append(f"Average drift score: {avg_score:.3f}")
        for name, score in top_features:
            if score > 0.15:
                evidence.append(f"Feature '{name}' drift: {score:.3f}")

        return {
            "is_covariate_shift": avg_score > 0.2,
            "drift_score": avg_score,
            "top_features": [name for name, _ in top_features],
            "evidence": evidence,
        }

    async def _analyze_data_quality(
        self,
        model_id: str,
        window_hours: int,
    ) -> dict[str, Any]:
        """Analyze data quality for issues."""
        # Check for null rate increases
        # Check for out-of-range values
        # Check for schema violations

        # Placeholder implementation
        return {
            "has_issues": False,
            "severity": "low",
            "description": "",
            "evidence": [],
            "affected_features": [],
        }

    async def _analyze_performance_patterns(
        self,
        model_id: str,
        window_hours: int,
    ) -> dict[str, Any]:
        """Analyze performance degradation patterns."""
        # Get performance metrics over time
        # Detect degradation trends

        # Placeholder implementation
        return {
            "has_degradation": False,
            "degradation_rate": 0.0,
            "evidence": [],
        }

    async def _analyze_temporal_patterns(
        self,
        model_id: str,
        window_hours: int,
    ) -> dict[str, Any]:
        """Analyze temporal patterns in drift."""
        end = datetime.utcnow()
        start = end - timedelta(hours=window_hours)

        reports = await self.storage.get_drift_reports(
            model_id=model_id,
            start_time=start,
            end_time=end,
        )

        if len(reports) < 6:  # Need enough data points
            return {"has_pattern": False}

        # Extract scores with timestamps
        scores_by_hour = {}
        for report in reports:
            hour = report.timestamp.hour
            if hour not in scores_by_hour:
                scores_by_hour[hour] = []
            scores_by_hour[hour].append(report.overall_score)

        # Check for hour-of-day pattern
        if len(scores_by_hour) > 4:
            avg_by_hour = {h: sum(s) / len(s) for h, s in scores_by_hour.items()}
            max_hour = max(avg_by_hour.items(), key=lambda x: x[1])
            min_hour = min(avg_by_hour.items(), key=lambda x: x[1])

            if max_hour[1] > min_hour[1] * 1.5:
                return {
                    "has_pattern": True,
                    "pattern_type": "hourly",
                    "evidence": [
                        f"Drift peaks at hour {max_hour[0]} ({max_hour[1]:.3f})",
                        f"Drift lowest at hour {min_hour[0]} ({min_hour[1]:.3f})",
                    ],
                }

        return {"has_pattern": False}

    async def _analyze_pipeline_health(
        self,
        model_id: str,
        window_hours: int,
    ) -> dict[str, Any]:
        """Analyze data pipeline health."""
        # Placeholder - would check latency, throughput, errors
        return {
            "has_issues": False,
            "description": "",
            "evidence": [],
        }

    async def _get_feature_stats_timeline(
        self,
        model_id: str,
        feature_name: str,
        start: datetime,
        end: datetime,
    ) -> list[dict[str, Any]]:
        """Get feature statistics over time."""
        # Placeholder
        return []

    def _detect_stat_anomalies(
        self,
        timeline: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Detect statistical anomalies."""
        # Placeholder
        return []

    async def _correlate_feature_with_drift(
        self,
        model_id: str,
        feature_name: str,
        start: datetime,
        end: datetime,
    ) -> dict[str, Any]:
        """Correlate feature with overall drift."""
        return {"is_significant": False, "coefficient": 0.0}

    def _feature_recommendations(
        self,
        findings: list[dict[str, Any]],
    ) -> list[str]:
        """Generate feature-specific recommendations."""
        recommendations = []

        for finding in findings:
            if finding["type"] == "anomaly":
                recommendations.append(
                    "Investigate data source for the detected anomalies"
                )
            elif finding["type"] == "drift_correlation":
                recommendations.append(
                    "This feature is a major contributor to drift. "
                    "Consider additional monitoring or transformation."
                )

        return recommendations or ["No specific recommendations at this time."]

    def _generate_summary(
        self,
        primary: RootCause | None,
        secondary: list[RootCause],
        model_id: str,
    ) -> str:
        """Generate analysis summary."""
        if not primary:
            return f"Root cause analysis for model '{model_id}' found no definitive causes."

        summary = f"Root cause analysis for model '{model_id}': "
        summary += f"Primary cause identified as {primary.category.value} "
        summary += f"with {primary.confidence.value} confidence. "
        summary += primary.description

        if secondary:
            summary += f" Additionally, {len(secondary)} secondary cause(s) were identified."

        return summary

    def _generate_overall_recommendations(
        self,
        causes: list[RootCause],
    ) -> list[str]:
        """Generate overall recommendations."""
        all_actions = []
        for cause in causes:
            all_actions.extend(cause.suggested_actions)

        # Deduplicate and prioritize
        seen = set()
        unique_actions = []
        for action in all_actions:
            if action not in seen:
                seen.add(action)
                unique_actions.append(action)

        return unique_actions[:5]  # Top 5 recommendations
